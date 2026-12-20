#!/usr/bin/env python3
"""Keep Mastodon's public route away from private apps and datastores."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "clusters/homelab/apps/mastodon"


def documents(name):
    return json.loads(subprocess.check_output([
        "yq", "eval-all", "-o=json", ". as $doc ireduce ([]; . + [$doc])",
        str(APP / name),
    ], text=True))


class Routes(unittest.TestCase):
    def test_tunnel_exposes_only_federation(self):
        configmap = ROOT / "clusters/homelab/apps/public-tunnel/configmap.yaml"
        config = subprocess.check_output(["yq", "-r", '.data["config.yaml"]', str(configmap)], text=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.yaml"
            path.write_text(config)
            subprocess.run(["cloudflared", "tunnel", "--config", str(path), "ingress", "validate"],
                           check=True, capture_output=True, text=True)
            public = [
                "/.well-known/webfinger?resource=acct:rodman@mastodon.stinkyboi.com",
                "/.well-known/host-meta", "/actor", "/actor/inbox", "/actor/outbox", "/inbox",
                "/ap/users/117500824684615471", "/ap/users/123/inbox",
                "/ap/users/123/statuses/456", "/ap/users/123/collections/456",
                "/ap/users/123/quote_authorizations/456", "/users/rodman/inbox",
                "/users/rodman/collections/featured", "/contexts/123-456/items", "/collections/123",
                "/emojis/123", "/system/media_attachments/files/123/456/original/abc123.png",
                "/system/media_attachments/thumbnails/123/456/original/abc123.jpg",
                "/system/accounts/avatars/123/456/original/abc123.png",
                "/system/custom_emojis/images/123/456/static/abc123.png",
            ]
            private = [
                "/", "/home", "/admin", "/admin/accounts", "/auth/sign_in", "/auth/sign_up",
                "/oauth/authorize", "/oauth/token", "/settings", "/sidekiq", "/pghero",
                "/api/v1/accounts/verify_credentials", "/api/v2/instance", "/api/v1/streaming",
                "/api/v1/streaming/", "/@rodman", "/@rodman/123", "/assets/app.js",
                "/.well-known/nodeinfo", "/nodeinfo/2.0", "/media_proxy/123/x", "/backups/123/download",
                "/ap/../admin", "/ap/%2e%2e/admin", "/ap/%252e%252e/admin",
                "/users/rodman/../../admin", "/users/rodman/%2e%2e/%2e%2e/admin",
                "/ap/%2f..%2fadmin", "/ap/%5c..%5cadmin", "/ap/123;../../admin",
                "/system/media_attachments/files/123/original/../../../../admin",
                "/inbox/admin", "/inbox.json", "/.well-known/webfinger/../../admin",
            ]
            for uri, origin in [(uri, "https://istio-ingressgateway.") for uri in public] + [
                    (uri, "http_status:404") for uri in private]:
                with self.subTest(uri=uri):
                    result = subprocess.check_output([
                        "cloudflared", "tunnel", "--config", str(path), "ingress", "rule",
                        "https://mastodon.stinkyboi.com" + uri,
                    ], text=True, stderr=subprocess.STDOUT)
                    self.assertIn("service: " + origin, result)

    def test_private_client_uses_tailnet_without_octelium(self):
        def read(path):
            return json.loads(subprocess.check_output(
                ["yq", "-o=json", ".", str(ROOT / path)], text=True))
        http = read("clusters/homelab/apps/traefik/routes.yaml")["http"]
        self.assertEqual(http["routers"]["mastodon"], {
            "entryPoints": ["websecure"], "rule": "Host(`mastodon.stinkyboi.com`)",
            "service": "mastodon", "tls": {},
        })
        self.assertEqual(http["services"]["mastodon"]["loadBalancer"], {
            "serversTransport": "mastodon",
            "servers": [{"url": "https://istio-ingressgateway.istio-system.svc.cluster.local:443"}],
        })
        self.assertEqual(http["serversTransports"]["mastodon"], {
            "serverName": "mastodon.stinkyboi.com"})
        names = read("clusters/homelab/apps/traefik/values.yaml")["service"]["private"]["annotations"]["coredns.io/hostname"]
        self.assertIn("mastodon.stinkyboi.com", names.split(","))
        catalog = json.loads(subprocess.check_output([
            "yq", "ea", "-o=json", ". as $doc ireduce ([]; . + [$doc])",
            str(ROOT / "openwiki/examples/octelium/homelab-services.yaml"),
        ], text=True))
        self.assertFalse(any(r.get("kind") == "Service" and
                             r["metadata"]["name"] in ("mastodon", "mastodon.default")
                             for r in catalog))

    def test_fresh_bootstrap_creates_backup_before_verification(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APP)], text=True)
        resources = json.loads(subprocess.check_output([
            "yq", "eval-all", "-o=json", ". as $doc ireduce ([]; . + [$doc])", "-",
        ], input=rendered, text=True))
        by_name = {r["metadata"]["name"]: r for r in resources}
        backup = by_name["mastodon-initial-backup-v2"]
        verify = by_name["mastodon-restore-verification-v4"]
        scheduled = by_name["mastodon-restore-verification"]
        self.assertEqual(verify["spec"], scheduled["spec"]["jobTemplate"]["spec"])
        verify_template = verify["spec"]["template"]
        verify_pod = verify_template["spec"]
        backup_pod = backup["spec"]["template"]["spec"]
        self.assertEqual(backup_pod["nodeSelector"], {"kubernetes.io/hostname": "zimaboard-1"})
        self.assertEqual(verify_pod["nodeSelector"], {"homelab.stuhlmuller.dev/batch-memory": "6gi-plus"})
        batch_label = "homelab.stuhlmuller.dev/batch"
        self.assertEqual(verify_template["metadata"]["labels"][batch_label], "exclusive")
        self.assertEqual(verify_pod["affinity"]["podAntiAffinity"]["requiredDuringSchedulingIgnoredDuringExecution"], [{
            "topologyKey": "kubernetes.io/hostname",
            "namespaceSelector": {},
            "labelSelector": {"matchLabels": {batch_label: "exclusive"}},
        }])
        backup_image = backup_pod["containers"][0]["image"]
        self.assertTrue(backup_image.startswith("harbor.stinkyboi.com/mirror/docker.io/library/postgres:"))
        self.assertEqual(verify_pod["containers"][0]["image"], backup_image)
        self.assertEqual(scheduled["spec"]["schedule"], "35 3 * * *")
        self.assertEqual(scheduled["spec"]["timeZone"], "America/Los_Angeles")
        self.assertFalse(scheduled["spec"]["suspend"])
        self.assertEqual(scheduled["spec"]["concurrencyPolicy"], "Forbid")
        nightly = by_name["mastodon-backup"]["spec"]["jobTemplate"]["spec"]
        command = nightly["template"]["spec"]["containers"][0]["command"]
        self.assertEqual(command[3], "mastodon-backup")
        command[3] = backup["metadata"]["name"]
        self.assertEqual(backup["spec"], nightly)
        for pod, account in ((backup_pod, "mastodon-dump"), (verify_pod, "mastodon-restore")):
            self.assertEqual(pod["serviceAccountName"], account)
            self.assertFalse(pod["automountServiceAccountToken"])
            self.assertEqual(by_name[account]["kind"], "ServiceAccount")
            self.assertFalse(by_name[account]["automountServiceAccountToken"])
        offline = by_name["mastodon-offline-backups"]["spec"]
        self.assertEqual(offline["policyTypes"], ["Ingress", "Egress"])
        self.assertNotIn("ingress", offline)
        self.assertNotIn("egress", offline)
        labels = [job["spec"]["template"]["metadata"]["labels"]["app.kubernetes.io/name"]
                  for job in (backup, verify)]
        self.assertEqual(offline["podSelector"], {"matchExpressions": [
            {"key": "app.kubernetes.io/name", "operator": "In", "values": labels},
        ]})
        self.assertEqual(by_name["mastodon-datastores"]["spec"], {
            "podSelector": {}, "policyTypes": ["Ingress", "Egress"], "ingress": [], "egress": [],
        })
        for source, rendered_job in (("initial-backup-job.yaml", backup), ("restore-verification-job.yaml", verify)):
            source_pod = documents(source)[0]["spec"]["template"]["spec"]
            for key, value in source_pod.items():
                self.assertEqual(value, rendered_job["spec"]["template"]["spec"][key])
        def wave(resource):
            return int(resource["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"])
        self.assertLess(wave(documents("bootstrap-job.yaml")[0]), wave(backup))
        self.assertLess(wave(backup), wave(verify))

    def test_restore_failure_cannot_report_success(self):
        script = documents("restore-verification-cronjob.yaml")[0]["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["args"][0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "restore").mkdir()
            backup = root / "backup/database/20261025T100000Z"
            backup.mkdir(parents=True)
            (backup / "SHA256SUMS").write_text("")
            binaries = root / "bin"
            binaries.mkdir()
            for name in ("sha256sum", "initdb", "pg_ctl", "createdb", "psql", "pg_restore"):
                path = binaries / name
                path.write_text("#!/bin/sh\n" + ("exit 1\n" if name == "pg_restore" else "echo t\n"))
                path.chmod(0o700)
            script = script.replace("/restore", str(root / "restore")).replace("/backup", str(root / "backup"))
            result = subprocess.run(["/bin/sh", "-ec", script], text=True, capture_output=True,
                                    env={**os.environ, "PATH": str(binaries) + os.pathsep + os.environ["PATH"]})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("restore failed", result.stderr)
            self.assertNotIn("catalog verified", result.stdout)

    def test_restore_cannot_mount_production_database_or_credentials(self):
        cron = documents("restore-verification-cronjob.yaml")[0]
        job = cron["spec"]["jobTemplate"]
        pod = job["spec"]["template"]["spec"]
        self.assertFalse(pod["automountServiceAccountToken"])
        claims = [v["persistentVolumeClaim"] for v in pod["volumes"] if "persistentVolumeClaim" in v]
        self.assertEqual(claims, [{"claimName": "mastodon-backup", "readOnly": True}])
        self.assertFalse(any("secret" in v for v in pod["volumes"]))
        self.assertEqual(job["spec"]["backoffLimit"], 0)
        self.assertEqual(int(cron["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"]), 4)
    def test_native_egress_is_bound_to_rendered_workload_identities(self):
        rendered = subprocess.check_output(["kubectl", "kustomize", str(APP)])
        resources = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", "-"], input=rendered))
        specs = {(o["kind"], o["metadata"]["name"]): o["spec"] for o in resources if "spec" in o}
        name = "app.kubernetes.io/name"
        account = "io.cilium.k8s.policy.serviceaccount"
        namespace = "k8s:io.kubernetes.pod.namespace"
        cilium = "CiliumNetworkPolicy"
        web, sidekiq, streaming = ("mastodon-web", "mastodon-sidekiq", "mastodon-streaming")
        postgres, redis = ("mastodon-postgres", "mastodon-redis")
        migrate, bootstrap, database_role = ("mastodon-migrate", "mastodon-owner-bootstrap", "mastodon-database-role")
        clients = (web, sidekiq, streaming, migrate, bootstrap)
        identities = {(o["metadata"]["name"], o.get("automountServiceAccountToken"))
                      for o in resources if o["kind"] == "ServiceAccount"}
        self.assertEqual({n for (kind, n) in specs if kind == cilium}, {*clients, postgres, redis})

        def selector(subject):
            return {"matchLabels": {name: subject, account: subject}}

        for kind, subjects in (("Deployment", (web, sidekiq, streaming)), ("StatefulSet", (postgres, redis)),
                               ("Job", (migrate, bootstrap, database_role))):
            for subject in subjects:
                workload = specs[kind, subject]
                template = workload["template"]
                self.assertEqual(template["spec"]["serviceAccountName"], subject)
                self.assertIs(template["spec"]["automountServiceAccountToken"], False)
                self.assertIn((subject, False), identities)
                if kind != "Job":
                    self.assertEqual(workload["replicas"], 0 if kind == "Deployment" else 1)
                if subject != database_role:
                    self.assertEqual(template["metadata"]["labels"][name], subject)
                    self.assertEqual(specs[cilium, subject]["endpointSelector"], selector(subject))

        def peer(subject):
            return {"matchLabels": {namespace: "mastodon", **selector(subject)["matchLabels"]}}

        def ports(*pairs):
            return [{"ports": [{"port": str(port), "protocol": proto} for port, proto in pairs]}]

        core = {"toEndpoints": [{"matchLabels": {
            namespace: "kube-system", "k8s:k8s-app": "kube-dns", account: "coredns",
        }}], "toPorts": ports((53, "UDP"), (53, "TCP"))}
        dns_source = ROOT / "clusters/homelab/platform/dns/networkpolicy.yaml"
        dns_policies = json.loads(subprocess.check_output(["yq", "ea", "-o=json", "[.]", str(dns_source)]))
        dns, = [x["spec"] for x in dns_policies
                if x["kind"] == cilium and x["metadata"]["name"] == "coredns"]
        dns_peers = [x for x in dns["ingress"][0]["fromEndpoints"]
                     if x["matchLabels"][namespace] == "mastodon"]
        self.assertEqual(dns_peers, [{"matchLabels": {namespace: "mastodon"}, "matchExpressions": [{
            "key": account, "operator": "In", "values": sorted(clients),
        }]}])
        store = {"toEndpoints": [peer(postgres), peer(redis)], "toPorts": ports((15008, "TCP"))}
        for destination in (postgres, redis):
            self.assertNotIn("egress", specs[cilium, destination])
            self.assertEqual(specs[cilium, destination]["ingress"], [{
                "fromEndpoints": [peer(client) for client in clients], "toPorts": ports((15008, "TCP")),
            }])
        for subject in (streaming, migrate, bootstrap):
            self.assertEqual(specs[cilium, subject]["egress"], [core, store])
        config = documents("configmap.yaml")[0]["data"][".env.production"]
        entries = dict(line.split("=", 1) for line in config.splitlines() if "=" in line)
        smtp = {"toFQDNs": [{"matchName": entries["SMTP_SERVER"]}],
                "toPorts": ports((int(entries["SMTP_PORT"]), "TCP"))}
        observed_dns = {**core, "toPorts": [{**core["toPorts"][0], "rules": {"dns": [{"matchPattern": "*"}]}}]}
        for subject in (web, sidekiq):
            dns_rule, store_rule, federation, smtp_rule = specs[cilium, subject]["egress"]
            self.assertEqual([dns_rule, store_rule, smtp_rule], [observed_dns, store, smtp])
            self.assertEqual(set(federation), {"toCIDRSet", "toPorts"})
            self.assertEqual(federation["toPorts"], ports((80, "TCP"), (443, "TCP")))
            self.assertEqual(federation["toCIDRSet"], [{
                "cidr": "0.0.0.0/0", "except": [
                    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
                    "192.0.0.0/24", "192.0.2.0/24", "192.168.0.0/16", "198.18.0.0/15",
                    "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4",
                ],
            }])
        self.assertEqual(specs["NetworkPolicy", "mastodon-federation-egress"]["egress"], [])
        self.assertEqual(specs["NetworkPolicy", "mastodon-gateway-ingress"]["ingress"], [])

    def test_public_route_only_reaches_mastodon(self):
        spec = documents("virtualservice.yaml")[0]["spec"]
        self.assertEqual(spec["hosts"], ["mastodon.stinkyboi.com"])
        self.assertEqual(spec["gateways"], ["istio-system/tailnet-gateway"])
        streaming, web = spec["http"]
        self.assertEqual(streaming["match"], [
            {"uri": {"exact": "/api/v1/streaming"}},
            {"uri": {"prefix": "/api/v1/streaming/"}},
        ])
        for route, service, port in [
            (streaming, "mastodon-streaming", 4000), (web, "mastodon-web", 3000),
        ]:
            self.assertEqual(route["route"], [{"destination": {
                "host": f"{service}.mastodon.svc.cluster.local", "port": {"number": port},
            }}])
        self.assertNotIn("match", web)

    def test_streaming_trust_avoids_unsafe_ipv6_subnets(self):
        environment = documents("configmap.yaml")[0]["data"]["streaming.env"]
        entries = dict(line.split("=", 1) for line in environment.splitlines() if "=" in line)
        self.assertEqual(entries["TRUSTED_PROXY_IP"], "loopback,uniquelocal")

    def test_cold_start_dependencies_precede_postgres(self):
        postgres = documents("postgres.yaml")[1]
        postgres_wave = int(postgres["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"])
        for name in ("serviceaccount.yaml", "externalsecret.yaml", "initdb-configmap.yaml", "storage.yaml"):
            for dependency in documents(name):
                wave = dependency["metadata"].get("annotations", {}).get("argocd.argoproj.io/sync-wave", "0")
                with self.subTest(resource=dependency["metadata"]["name"]):
                    self.assertLess(int(wave), postgres_wave)

    def test_application_credentials_and_native_image_user(self):
        for name in ("workloads.yaml", "migration.yaml", "bootstrap-job.yaml"):
            for resource in documents(name):
                if resource["kind"] not in ("Deployment", "Job"):
                    continue
                context = resource["spec"]["template"]["spec"]["securityContext"]
                self.assertEqual(context["runAsUser"], 991)
                self.assertEqual(context["runAsGroup"], 991)
                self.assertEqual(context["fsGroup"], 65534)
        postgres = documents("postgres.yaml")[1]
        role = documents("database-role-job.yaml")[0]
        self.assertLess(int(postgres["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"]),
                        int(role["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"]))
        runtime = documents("runtime-externalsecret.yaml")[0]["spec"]
        self.assertEqual(runtime["target"]["template"]["data"]["runtime-v2"], "ready")
        migration = documents("migration.yaml")[0]["spec"]["template"]["spec"]
        projection = next(v["secret"] for v in migration["volumes"] if v["name"] == "runtime")
        self.assertEqual(projection["secretName"], runtime["target"]["name"])
        self.assertFalse(projection.get("optional", False))
        self.assertEqual({item["key"] for item in projection["items"]}, {
            "runtime-v2", ".env.production", "vapid.pem", "smtp-password",
        })
        paths = {item["remoteRef"]["key"] for item in runtime["data"]}
        self.assertIn("/homelab/mastodon/postgres-app-password", paths)
        self.assertNotIn("/homelab/mastodon/postgres-password", paths)
        for environment in documents("configmap.yaml")[0]["data"].values():
            self.assertIn("DB_USER=mastodon_app\n", environment)
            self.assertIn("DB_PASS={{ .postgres_app_password }}", environment)
        redis = documents("redis.yaml")[1]["spec"]["template"]["spec"]
        auth = next(v["secret"] for v in redis["volumes"] if v["name"] == "auth")
        self.assertEqual(auth["items"], [{"key": "REDIS_PASSWORD", "path": "REDIS_PASSWORD"}])

    def test_gateway_cannot_reach_datastore_ports(self):
        rules = {o["metadata"]["name"]: o["spec"] for o in documents("authorizationpolicy.yaml")}
        self.assertEqual(rules["mastodon-strict"]["mtls"]["mode"], "STRICT")
        self.assertEqual(rules["mastodon-default-deny"], {})
        self.assertEqual(rules["mastodon-services"], {"action": "ALLOW", "rules": []})
        clients = ["cluster.local/ns/mastodon/sa/mastodon-" + role for role in (
            "web", "sidekiq", "streaming", "migrate", "owner-bootstrap",
        )]
        gateway = ["cluster.local/ns/istio-system/sa/istio-ingressgateway"]
        for role, callers, port in (("web", gateway, 3000), ("streaming", gateway, 4000),
                                    ("postgres", clients, 5432), ("redis", clients, 6379)):
            self.assertEqual(rules[f"mastodon-{role}"], {
                "selector": {"matchLabels": {"app.kubernetes.io/name": f"mastodon-{role}"}},
                "action": "ALLOW",
                "rules": [{"from": [{"source": {"principals": callers}}],
                           "to": [{"operation": {"ports": [str(port)]}}]}],
            })


if __name__ == "__main__":
    unittest.main()
