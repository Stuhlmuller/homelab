#!/usr/bin/env python3
"""Keep staged Istio Helm image values bound to the reviewed mirror catalog."""

import json
import re
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAYS = ROOT / "clusters/homelab/apps/istio/upgrade-1.28.10"
CATALOG = json.loads((ROOT / "scripts/config/harbor-images.json").read_text())["images"]


def image(repository, version):
    prefix = f"{repository}:{version}-distroless@sha256:"
    matches = [entry["source"] for entry in CATALOG if entry["source"].startswith(prefix)]
    if len(matches) != 1 or not re.fullmatch(r"[0-9a-f]{64}", matches[0][len(prefix):]):
        raise AssertionError(f"missing or ambiguous reviewed Istio image: {repository}:{version}")
    return f"{repository}@sha256:{matches[0][len(prefix):]}"


class IstioImageOverlays(unittest.TestCase):
    def test_same_version_harbor_istio_selections_stay_held_and_catalog_bound(self):
        stack = (ROOT / "IaC/homelab/us-west-2/apps/istio/stack.hcl").read_text()
        for component, repository in (("cni", "install-cni"), ("ztunnel", "ztunnel")):
            with self.subTest(component=component):
                self.assertRegex(stack, rf'(?m)^    {component} += "upstream"$')
                version, = re.findall(rf'(?m)^        chart += "{component}"\n[^\n]+\n'
                                      r'        targetRevision = "([^"]+)"$', stack)
                source = image(f"docker.io/istio/{repository}", version)
                tagged = source.replace("@", f":{version}-distroless@")
                selector = "${local." + component + "_image.prefix}"
                self.assertIn(f'value = "{selector}{tagged}"', stack)
                self.assertIn(f'local.{component}_image.on_delete ? {{ values = local.on_delete_values }} : {{}}', stack)
        self.assertRegex(stack, r'(?m)^    upstream-on-delete = \{ prefix = "", on_delete = true \}$')
        self.assertRegex(stack, r'(?m)^    harbor-on-delete += \{ prefix = "harbor[.]stinkyboi[.]com/mirror/", on_delete = true \}$')
        self.assertRegex(stack, r'(?m)^      type += "OnDelete"$')
        self.assertRegex(stack, r"(?m)^      rollingUpdate = null$")
        self.assertRegex(stack, r"(?m)^ +\], local.ztunnel_image.on_delete \? \[\] : \[$")

    def test_staged_multus_mirror_inherits_both_images_and_holds_restarts(self):
        multus = ROOT / "clusters/homelab/platform/multus"
        def render(overlay):
            manifest = subprocess.check_output(["kubectl", "kustomize", str(overlay)], text=True)
            return json.loads(subprocess.check_output(
                ["yq", "eval-all", "-o=json", ". as $doc ireduce ([]; . + [$doc])", "-"],
                input=manifest, text=True,
            ))

        held_overlay = multus.with_name("multus-on-delete")
        staged = multus.with_name("multus-harbor-staged")
        with ThreadPoolExecutor(max_workers=3) as workers:
            active, held, mirrored = workers.map(render, (multus, held_overlay, staged))
        daemonset, = [item for item in active if item["kind"] == "DaemonSet"]
        self.assertEqual(daemonset["spec"]["updateStrategy"], {"type": "RollingUpdate"})
        daemonset["spec"]["updateStrategy"] = {"type": "OnDelete"}
        self.assertEqual(held, active)
        pod = daemonset["spec"]["template"]["spec"]
        sources = set()
        for slot in ("initContainers", "containers"):
            container, = pod[slot]
            sources.add(container["image"])
            container["image"] = f"harbor.stinkyboi.com/mirror/{container['image']}"
        source, = sources
        self.assertRegex(source, r"^ghcr[.]io/k8snetworkplumbingwg/multus-cni:[^@]+@sha256:[0-9a-f]{64}$")
        self.assertEqual(sum(entry["source"] == source for entry in CATALOG), 1)
        self.assertEqual(mirrored, active)
        # Kustomize must inherit future pin changes from the active manifest.
        overlay = (staged / "kustomization.yaml").read_text()
        self.assertNotRegex(overlay, r"(?m)^\s*(newTag|digest):")
        registration = ROOT / "IaC/homelab/us-west-2/apps/platform-multus/stack.hcl"
        registered = registration.read_text()
        self.assertIn('path           = "clusters/homelab/platform/multus"', registered)
        self.assertNotIn(staged.name, registered)
        self.assertNotIn(held_overlay.name, registered)

    def test_exact_staged_values_match_reviewed_catalog(self):
        pilot = image("docker.io/istio/pilot", "1.28.10")
        cni = image("docker.io/istio/install-cni", "1.28.10")
        ztunnel = image("docker.io/istio/ztunnel", "1.28.10")
        old_proxy = image("docker.io/istio/proxyv2", "1.27.3")
        new_proxy = image("docker.io/istio/proxyv2", "1.28.10")
        expected = {
            "istiod-images.json": {"image": pilot, "global": {"proxy": {"image": old_proxy}}},
            "istiod-final-images.json": {"image": pilot, "global": {"proxy": {"image": new_proxy}}},
            "cni-images.json": {"image": cni},
            "ztunnel-images.json": {"image": ztunnel},
            "gateway-images.json": {
                "podAnnotations": {"sidecar.istio.io/proxyImage": new_proxy}
            },
        }
        self.assertEqual({path.name for path in OVERLAYS.glob("*.json")}, set(expected))
        for name, values in expected.items():
            with self.subTest(name=name):
                self.assertEqual(json.loads((OVERLAYS / name).read_text()), values)


if __name__ == "__main__":
    unittest.main()
