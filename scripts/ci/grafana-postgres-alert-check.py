#!/usr/bin/env python3
"""Test the provisioned PostgreSQL availability query and Grafana threshold."""
import json
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[2]
TARGETS = (
    ('affine', 'affine-postgres-0'),
    ('automation', 'n8n-postgres-0'),
    ('media', 'media-postgres-local-0'),
)
RETIRED = ('octelium-storage', 'octelium-postgres-0')


def labels(target, extra=''):
    namespace, pod = target
    return f'{{container="postgres",namespace="{namespace}",pod="{pod}"{extra}}}'


def series(target, values, result='successful'):
    return {
        'series': 'prober_probe_total' + labels(target, f',probe_type="Readiness",result="{result}"'),
        'values': values,
    }


def fixture(name, input_series, failing, query, condition):
    expected = [{'labels': labels(target), 'value': int(target in failing)} for target in TARGETS]
    return {
        'name': name,
        'interval': '30s',
        'input_series': input_series,
        'promql_expr_test': [
            {'expr': query, 'eval_time': '3m', 'exp_samples': expected},
            {'expr': condition, 'eval_time': '3m',
             'exp_samples': [sample for sample in expected if sample['value'] > 0]},
        ],
    }


def main():
    path = ROOT / 'clusters/homelab/apps/grafana/values.yaml'
    values = json.loads(subprocess.check_output(['yq', '-o=json', '.', str(path)], timeout=15))
    groups = values['alerting']['rules.yaml']['groups']
    uid = 'homelab-postgres-unavailable'
    (group, rule), = [(group, rule) for group in groups for rule in group['rules'] if rule['uid'] == uid]
    models = {entry['refId']: entry['model'] for entry in rule['data']}
    threshold = models[rule['condition']]
    reducer = models[threshold['expression']]
    source = models[reducer['expression']]
    assert source['instant'] and not source['range']
    assert reducer['type'] == 'reduce' and reducer['reducer'] == 'last'
    assert threshold['type'] == 'threshold'
    assert threshold['conditions'][0]['evaluator'] == {'type': 'gt', 'params': [0]}
    assert rule['for'] == '3m' and rule['noDataState'] == 'OK' and rule['execErrState'] == 'Alerting'

    query = source['expr']
    condition = f'({query}) > 0'
    healthy = [series(target, '0+3x9') for target in TARGETS]
    tests = [
        fixture('active targets healthy and retired target absent', healthy, (), query, condition),
        fixture('retired target still present with its old flat counter',
                [*healthy, series(RETIRED, '19x9')], (), query, condition),
    ]
    for target in TARGETS:
        others = [series(other, '0+3x9') for other in TARGETS if other != target]
        tests.extend([
            fixture(f'{target[1]} counter stalled', [*others, series(target, '17x9')],
                    (target,), query, condition),
            fixture(f'{target[1]} never reported a successful probe',
                    [*others, series(target, '0+3x9', 'failed')], (target,), query, condition),
        ])
    tests.append(fixture('old success samples outside the two-minute window',
                         [*healthy[1:], series(TARGETS[0], '1 _ _ _ _ _ _ _ _')],
                         (TARGETS[0],), query, condition))
    with tempfile.TemporaryDirectory(prefix='grafana-postgres-alert-') as directory:
        test_file = Path(directory) / 'fixture.json'
        test_file.write_text(json.dumps({'rule_files': [], 'evaluation_interval': group['interval'], 'tests': tests}))
        subprocess.run(['promtool', 'test', 'rules', str(test_file)], check=True, timeout=60)


if __name__ == '__main__':
    main()
