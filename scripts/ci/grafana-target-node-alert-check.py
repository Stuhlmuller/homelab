#!/usr/bin/env python3
"""Check the provisioned Grafana scrape target, node and telemetry alerts."""
import json
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
TARGETS = 'homelab-target-down'
READINESS = 'homelab-node-not-ready'
INVENTORY = 'homelab-expected-node-missing'
TELEMETRY = 'homelab-kube-state-metrics-down'
EXPECTED_NODES = ('acer', 'zimaboard-0', 'zimaboard-1', 'zimaboard-2')
EVALUATORS = {
    TARGETS: ('gt', 0, '10m', 'OK'),
    READINESS: ('gt', 0, '5m', 'OK'),
    INVENTORY: ('lt', 4, '5m', 'OK'),
    TELEMETRY: ('lt', 1, '5m', 'Alerting'),
}


def load_queries():
    path = ROOT / 'clusters/homelab/apps/grafana/values.yaml'
    values = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(path)], timeout=15))
    rules = [(group, rule) for group in values['alerting']['rules.yaml']['groups'] for rule in group['rules']]
    queries = {}
    for uid, (operator, limit, hold, no_data) in EVALUATORS.items():
        (group, rule), = [(group, rule) for group, rule in rules if rule['uid'] == uid]
        models = {entry['refId']: entry['model'] for entry in rule['data']}
        threshold = models[rule['condition']]
        reducer = models[threshold['expression']]
        source = models[reducer['expression']]
        assert group['interval'] == '1m'
        assert rule['for'] == hold and rule['noDataState'] == no_data and rule['execErrState'] == 'Alerting'
        assert source['instant'] and not source['range']
        assert reducer['type'] == 'reduce' and reducer['reducer'] == 'last'
        assert threshold['type'] == 'threshold'
        assert threshold['conditions'][0]['evaluator'] == {'type': operator, 'params': [limit]}
        queries[uid] = source['expr']
    return queries


def up(job, value, instance='fixture'):
    return f'up{{job="{job}",instance="{instance}"}}', value


def readiness_labels(node, condition='Ready', status='true'):
    return f'{{node="{node}",condition="{condition}",status="{status}",job="kube-state-metrics"}}'


def readiness(node, value, condition='Ready', status='true'):
    return 'kube_node_status_condition' + readiness_labels(node, condition, status), value


def node_info(node, instance='fixture'):
    return f'kube_node_info{{node="{node}",instance="{instance}"}}', 1


def fixture(name, series, expectations, queries):
    assertions = []
    for uid, samples in expectations.items():
        query = queries[uid]
        operator, limit, _, _ = EVALUATORS[uid]
        if operator == 'gt':
            condition = f'({query}) > {limit}'
            firing = [sample for sample in samples if sample[1] > limit]
        else:
            condition = f'({query}) < {limit}'
            firing = [sample for sample in samples if sample[1] < limit]
        for expression, expected in ((query, samples), (condition, firing)):
            assertions.append({
                'expr': expression,
                'eval_time': '10m',
                'exp_samples': [{'labels': labels, 'value': value} for labels, value in expected],
            })
    return {
        'name': name,
        'interval': '1m',
        'input_series': [{'series': label, 'values': f'{value}x12'} for label, value in series],
        'promql_expr_test': assertions,
    }


def main():
    queries = load_queries()
    ksm = up('kube-state-metrics', 1)
    nodes = [node_info(node) for node in EXPECTED_NODES]
    additional_nodes = [node_info('acer', 'other-scrape'), node_info('unexpected')]
    tests = [
        fixture('two scrape targets down among healthy targets',
                [ksm, up('fixture-down', 0), up('fixture-down', 0, 'second')],
                {TARGETS: [('{}', 2)]}, queries),
        fixture('all scrape targets healthy', [ksm, up('fixture-up', 1)], {TARGETS: []}, queries),
        fixture('observed readiness for expected nodes',
                [ksm, readiness('acer', 0), readiness('acer', 1, status='false'),
                 readiness('zimaboard-0', 0), readiness('zimaboard-0', 1, status='unknown'),
                 readiness('zimaboard-1', 1), readiness('zimaboard-1', 1, condition='MemoryPressure'),
                 readiness('unexpected', 0)],
                {READINESS: [(readiness_labels('acer'), 1), (readiness_labels('zimaboard-0'), 1),
                             (readiness_labels('zimaboard-1'), 0)]}, queries),
        fixture('four distinct expected nodes', [ksm, *nodes, *additional_nodes],
                {INVENTORY: [('{}', 4)]}, queries),
        fixture('one expected node missing', [ksm, *nodes[:3], *additional_nodes],
                {INVENTORY: [('{}', 3)]}, queries),
        fixture('zero expected nodes with telemetry healthy', [ksm, node_info('unexpected')],
                {INVENTORY: [('{}', 0)], READINESS: [], TELEMETRY: [('{}', 1)]}, queries),
        fixture('exporter down with retained node metrics', [up('kube-state-metrics', 0), *nodes[:3]],
                {INVENTORY: [], TELEMETRY: [('{}', 0)]}, queries),
        fixture('all telemetry absent', [],
                {TARGETS: [], READINESS: [], INVENTORY: [], TELEMETRY: [('{}', 0)]}, queries),
    ]
    with tempfile.TemporaryDirectory(prefix='grafana-target-node-alert-') as directory:
        test_file = Path(directory) / 'fixture.json'
        test_file.write_text(json.dumps({'rule_files': [], 'evaluation_interval': '1m', 'tests': tests}))
        subprocess.run(['promtool', 'test', 'rules', str(test_file)], check=True, timeout=60)


if __name__ == '__main__':
    main()
