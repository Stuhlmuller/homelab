#!/usr/bin/env python3
"""Validate Harbor scan-coverage and Grafana evaluator alert rules."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
PROMETHEUS = ROOT / "clusters/homelab/apps/prometheus"
RULE = PROMETHEUS / "harbor-scan-health-prometheusrules.yaml"
PROJECTS = ("homelab", "mirror", "proxy-dockerhub", "proxy-ghcr", "proxy-quay", "agentbox")
PROMTOOL = shutil.which("promtool")
if not PROMTOOL:
    raise SystemExit("promtool is required; run inside nix develop")


def command_json(command, input_text=None):
    return json.loads(
        subprocess.check_output(command, input=input_text, text=True, timeout=30)
    )


rule_resource = command_json(["yq", "-o=json", ".", str(RULE)])
rule = rule_resource["spec"]
resources = command_json(["yq", "-o=json", ".resources", str(PROMETHEUS / "kustomization.yaml")])
if RULE.name not in resources:
    raise SystemExit("Harbor scan-health rules are absent from the Prometheus Kustomization")
rendered = subprocess.run(
    ["kubectl", "kustomize", str(PROMETHEUS)], check=True, capture_output=True, text=True, timeout=60
).stdout
rendered_rules = command_json(
    [
        "yq",
        "ea",
        "-o=json",
        "-I=0",
        'select(.kind == "PrometheusRule" and .metadata.name == "harbor-scan-health")',
        "-",
    ],
    input_text=rendered,
)
if rendered_rules != rule_resource:
    raise SystemExit("Rendered Harbor scan-health PrometheusRule differs from its source")

alerts = {
    item["alert"]: item
    for group in rule["groups"]
    for item in group["rules"]
    if "alert" in item
}
expected_alerts = {
    "HarborScanCollectorStale": "1m",
    "HarborExpectedProjectMetricsMissing": "5m",
    "HarborUnscannedManifestsPersistent": "25m",
    "GrafanaRuleEvaluationFailures": "10m",
}
if {name: alert["for"] for name, alert in alerts.items()} != expected_alerts:
    raise SystemExit("Harbor scan-health alert set or persistence windows changed unexpectedly")


def repeat(value, count):
    return f"{value}x{count - 1}"


def rising(start, step, count):
    return f"{start}+{step}x{count - 1}"


def metric(name, values, project=None):
    labels = f'{{project="{project}"}}' if project else ""
    return {"series": f"{name}{labels}", "values": values}


def all_project_metrics(count=41, unscanned=None):
    unscanned = unscanned or {}
    critical, scanned = repeat(3, count), repeat(0, count)
    samples = []
    for project in PROJECTS:
        samples.append(metric("harbor_vulnerability_critical_total", critical, project))
        samples.append(
            metric(
                "harbor_vulnerability_unscanned_images",
                unscanned.get(project, scanned),
                project,
            )
        )
    return samples


def count_firing(alert_name, projects=None):
    expression = f'ALERTS{{alertname="{alert_name}",alertstate="firing"}}'
    if projects is None:
        return {
            "expr": f"count({expression})",
            "exp_samples": [{"labels": "{}", "value": 1}],
        }
    return {
        "expr": f"count by (project) ({expression})",
        "exp_samples": [
            {"labels": f'{{project="{project}"}}', "value": 1} for project in projects
        ],
    }


def case(name, inputs, at, expected):
    return {
        "name": name,
        "interval": "1m",
        "input_series": inputs,
        "promql_expr_test": [
            {**count_firing(alert_name, projects), "eval_time": at}
            for alert_name, projects in expected.items()
        ],
    }


fresh = metric("harbor_vulnerability_collector_last_successful_timestamp_seconds", rising(1000, 60, 41))
base = all_project_metrics()
grafana_ok = metric("grafana_alerting_rule_evaluation_failures_total", repeat(0, 41))
tests = [
    case(
        "fresh zero coverage and nonzero CVEs are not scan-health alerts",
        [fresh, *base, grafana_ok],
        "30m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "collector missing persists",
        [],
        "5m",
        {
            "HarborScanCollectorStale": None,
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "collector timestamp is stale beyond cache age",
        [metric("harbor_vulnerability_collector_last_successful_timestamp_seconds", repeat(100, 41))],
        "15m",
        {
            "HarborScanCollectorStale": None,
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "a fresh replacement exporter supersedes the retired pod timestamp",
        [
            metric('harbor_vulnerability_collector_last_successful_timestamp_seconds{pod="old"}',
                   "0 60 120 180 240 stale"),
            metric('harbor_vulnerability_collector_last_successful_timestamp_seconds{pod="new"}',
                   "_ _ _ _ _ " + rising(300, 60, 36)),
            *base, grafana_ok,
        ],
        "20m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "collector freshness returns before the stale hold elapses",
        [metric("harbor_vulnerability_collector_last_successful_timestamp_seconds", " ".join(
            ["100"] * 14 + [str(60 * index) for index in range(14, 41)]
        )), *base, grafana_ok],
        "20m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "missing expected project series with a fresh collector",
        [fresh, *[
            sample for sample in base
            if sample["series"] not in {
                'harbor_vulnerability_critical_total{project="mirror"}',
                'harbor_vulnerability_unscanned_images{project="mirror"}',
            }
        ], grafana_ok],
        "7m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": ["mirror"],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "unscanned manifests survive scan and collector allowance",
        [fresh, *all_project_metrics(unscanned={
            "proxy-ghcr": repeat(2, 41),
        }), grafana_ok],
        "27m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": ["proxy-ghcr"],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "unscanned manifests clear after a transient scan delay",
        [fresh, *all_project_metrics(unscanned={
            "proxy-ghcr": " ".join(["2"] * 11 + ["0"] * 30),
        }), grafana_ok],
        "30m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "one Grafana evaluation failure clears without alert",
        [fresh, *base, metric("grafana_alerting_rule_evaluation_failures_total", " ".join(
            ["0", "0", "1"] + ["1"] * 38
        ))],
        "20m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": [],
        },
    ),
    case(
        "sustained Grafana rule evaluation failures fire",
        [fresh, *base, metric("grafana_alerting_rule_evaluation_failures_total", rising(0, 1, 41))],
        "15m",
        {
            "HarborScanCollectorStale": [],
            "HarborExpectedProjectMetricsMissing": [],
            "HarborUnscannedManifestsPersistent": [],
            "GrafanaRuleEvaluationFailures": None,
        },
    ),
]
# A single missing series must fire even if the project's other metric is healthy.
for project in PROJECTS:
    for metric_name in ("critical_total", "unscanned_images"):
        missing = f'harbor_vulnerability_{metric_name}{{project="{project}"}}'
        tests.append(case(
            f"fresh collector lacks {missing}",
            [fresh, *[sample for sample in base if sample["series"] != missing], grafana_ok],
            "7m",
            {"HarborExpectedProjectMetricsMissing": [project]},
        ))

recovery_samples = [fresh, *base, metric(
    "grafana_alerting_rule_evaluation_failures_total",
    " ".join([str(index) for index in range(16)] + ["15"] * 25),
)]
tests.append({
    "name": "Grafana evaluation alert fires and recovers when failures stop",
    "interval": "1m",
    "input_series": recovery_samples,
    "promql_expr_test": [
        {**count_firing("GrafanaRuleEvaluationFailures"), "eval_time": "15m"},
        {
            "expr": 'count(ALERTS{alertname="GrafanaRuleEvaluationFailures",alertstate="firing"})',
            "eval_time": "23m",
            "exp_samples": [],
        },
    ],
})

with tempfile.TemporaryDirectory(prefix="harbor-scan-health-") as directory:
    rule_file = Path(directory) / "rules.json"
    test_file = Path(directory) / "tests.json"
    rule_file.write_text(json.dumps(rule))
    test_file.write_text(json.dumps({"rule_files": [str(rule_file)], "evaluation_interval": "1m", "tests": tests}))
    subprocess.run([PROMTOOL, "check", "rules", str(rule_file)], check=True, timeout=60)
    subprocess.run([PROMTOOL, "test", "rules", str(test_file)], check=True, timeout=60)
