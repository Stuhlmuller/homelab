#!/usr/bin/env python3
"""Offline checks for the operator OAuth one-shot boundary and retry path."""

import contextlib
from email.message import Message
import importlib.util
from io import BytesIO, StringIO
import json
from pathlib import Path
import stat
import subprocess
import tempfile
import urllib.request
import urllib.response
from unittest.mock import patch


source = Path(__file__).resolve().parents[1] / 'tailscale-operator-oauth-rotate.py'
spec = importlib.util.spec_from_file_location('rotation', source)
rotation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rotation)
admin_key = rotation.API_KEY_PREFIX + 'fixture-secret'
new_id = 'fixture-client-id'
new_secret = 'fixture-new-client-secret'
old = {'client_id': 'old-id', 'client_secret': 'old-secret'}


def private_fixture(directory, name, value):
    path = directory / name
    path.write_text(value)
    path.chmod(0o600)
    return path


def check_api_transport():
    seen = []
    token_requests = []
    redirect_target = 'https://redirect.invalid/leak'

    class Transport(urllib.request.BaseHandler):
        handler_order = 400  # Before urllib's real HTTP(S) handlers.

        def https_open(self, request):
            seen.append((request.full_url, request.get_header('Authorization'),
                         request.has_proxy()))
            headers = Message()
            if request.full_url.endswith('/redirect'):
                headers['Location'] = redirect_target
                response = urllib.response.addinfourl(BytesIO(b''), headers,
                                                      request.full_url, code=302)
                response.msg = 'Found'
            elif request.full_url.endswith('/oauth/token'):
                token_requests.append((request.get_header('Content-type'), request.data,
                                       request.get_header('Authorization')))
                token = {'access_token': 'fixture-token', 'token_type': 'Bearer',
                         'scope': ' '.join(rotation.SCOPES)}
                response = urllib.response.addinfourl(BytesIO(json.dumps(token).encode()),
                                                      headers, request.full_url, code=200)
                response.msg = 'OK'
            else:
                response = urllib.response.addinfourl(BytesIO(b'{"keys": []}'), headers,
                                                      request.full_url, code=200)
                response.msg = 'OK'
            return response

        http_open = https_open

    build_opener = urllib.request.build_opener

    def in_process_opener(*handlers):
        return build_opener(*handlers, Transport())

    with patch.object(rotation.urllib.request, 'build_opener', side_effect=in_process_opener):
        for kwargs, credential in (({'bearer': admin_key}, admin_key),
                                   ({'method': 'POST', 'basic': (new_id, new_secret),
                                     'body': {'grant_type': 'client_credentials'}}, new_secret)):
            try:
                rotation.api_request('/redirect', **kwargs)
                raise AssertionError('Credentialed redirect accepted')
            except RuntimeError as error:
                assert 'redirect refused' in str(error)
                assert credential not in str(error)
        assert len(seen) == 2
        assert all(url.startswith(rotation.API) for url, _, _ in seen)

        # Proxy settings must not redirect either credential to another origin.
        proxy_vars = {name: 'http://proxy.invalid:8000' for name in
                      ('HTTP_PROXY', 'http_proxy', 'HTTPS_PROXY', 'https_proxy',
                       'ALL_PROXY', 'all_proxy')}
        proxy_vars.update(NO_PROXY='', no_proxy='')
        with patch.dict(rotation.os.environ, proxy_vars):
            assert rotation.api_request('/ok', bearer=admin_key) == {'keys': []}
            assert rotation.api_request('/ok', method='POST', basic=(new_id, new_secret),
                                        body={'grant_type': 'client_credentials'}) == {'keys': []}
        assert seen[-2] == (rotation.API + '/ok', f'Bearer {admin_key}', False)
        assert seen[-1] == (rotation.API + '/ok', 'Basic ' + rotation.base64.b64encode(
            f'{new_id}:{new_secret}'.encode()).decode(), False)

        rotation.verify_new_client({'client_id': new_id, 'client_secret': new_secret})
        assert len(token_requests) == 1
        content_type, payload, authorization = token_requests[0]
        assert content_type == 'application/x-www-form-urlencoded'
        assert rotation.urllib.parse.parse_qs(payload.decode(), strict_parsing=True) == {
            'grant_type': ['client_credentials'], 'scope': [' '.join(rotation.SCOPES)],
            'tags': [rotation.TAG]}
        assert authorization == 'Basic ' + rotation.base64.b64encode(
            f'{new_id}:{new_secret}'.encode()).decode()


check_api_transport()


with tempfile.TemporaryDirectory() as location:
    directory = Path(location)
    directory.chmod(0o700)
    key_file = private_fixture(directory, 'admin-key', admin_key + '\n')
    receipt = directory / 'receipt.json'
    assert rotation.read_api_key(key_file) == admin_key
    directory.chmod(0o755)
    try:
        rotation.read_api_key(key_file)
        raise AssertionError('Shared API key directory accepted')
    except RuntimeError:
        pass
    directory.chmod(0o700)
    key_file.chmod(0o644)
    try:
        rotation.read_api_key(key_file)
        raise AssertionError('Shared API key accepted')
    except RuntimeError:
        pass
    key_file.chmod(0o600)
    (directory / 'linked-key').symlink_to(key_file)
    try:
        rotation.read_api_key(directory / 'linked-key')
        raise AssertionError('Symlink API key accepted')
    except RuntimeError:
        pass
    (directory / 'repo-alias').symlink_to(rotation.ROOT)
    try:
        rotation.private_file(directory / 'repo-alias' / 'scripts' / 'receipt.json',
                              must_exist=False)
        raise AssertionError('Symlinked ancestor into repository accepted')
    except RuntimeError as error:
        assert 'outside the repository' in str(error)

    read_state = {name: {'Name': parameter, 'Type': 'SecureString', 'Version': 2,
                         'Value': old[name]} for name, parameter in rotation.PARAMETERS.items()}
    with patch.object(rotation, 'current_main', return_value='a' * 40), \
            patch.object(rotation, 'validate_contract'), \
            patch.object(rotation, 'ssm_state', return_value=read_state), \
            patch.object(rotation, 'api_request', return_value={'keys': []}) as api:
        revision, result, existing = rotation.preflight(admin_key, 'homelab', receipt)
        assert revision == 'a' * 40 and result == read_state and existing is None
        assert api.call_args.args == ('/tailnet/-/keys',)
        assert api.call_args.kwargs == {'bearer': admin_key}

    # A failed or interrupted POST leaves an ambiguous receipt and cannot mint twice.
    state = {name: {'Version': 2} for name in rotation.PARAMETERS}
    with patch.object(rotation, 'current_main', return_value='a' * 40), \
            patch.object(rotation, 'api_request', side_effect=RuntimeError(new_secret)) as api:
        try:
            rotation.create_client(admin_key, 'a' * 40, state, receipt)
            raise AssertionError('Failed create accepted')
        except RuntimeError:
            pass
        assert api.call_count == 1
    assert stat.S_IMODE(receipt.stat().st_mode) == 0o600
    assert rotation.read_receipt(receipt)['phase'] == 'creating'
    with patch.object(rotation, 'read_api_key', return_value=admin_key), \
            patch.object(rotation, 'receipt_path', return_value=receipt), \
            patch.object(rotation, 'preflight', return_value=('a' * 40, state, rotation.read_receipt(receipt))), \
            patch.object(rotation, 'api_request') as api, \
            contextlib.redirect_stderr(StringIO()) as error:
        assert rotation.main(['rotate', '--api-key-file', str(key_file), '--receipt', str(receipt),
                              '--aws-profile', 'homelab']) == 1
        assert not api.called
        assert new_secret not in error.getvalue()
    receipt.unlink()

    with (patch.object(rotation, 'current_main', side_effect=['a' * 40, 'b' * 40]),
          patch.object(rotation, 'api_request') as api):
        try:
            rotation.create_client(admin_key, 'a' * 40, state, receipt)
            raise AssertionError('Created an OAuth client after main advanced')
        except RuntimeError as error:
            assert str(error) == 'Main moved before OAuth client creation'
        assert not api.called
    assert not receipt.exists()

    def created(path, **kwargs):
        assert path == '/tailnet/-/keys'
        assert kwargs['method'] == 'POST'
        assert kwargs['bearer'] == admin_key
        assert kwargs['body']['keyType'] == 'client'
        assert kwargs['body']['scopes'] == list(rotation.SCOPES)
        assert kwargs['body']['tags'] == [rotation.TAG]
        return {'keyType': 'client', 'id': new_id, 'key': new_secret,
                'scopes': list(rotation.SCOPES), 'tags': [rotation.TAG]}

    with patch.object(rotation, 'current_main', return_value='a' * 40), \
            patch.object(rotation, 'api_request', side_effect=created) as api:
        record = rotation.create_client(admin_key, 'a' * 40, state, receipt)
        assert api.call_count == 1
    assert record['phase'] == 'created'
    assert rotation.read_receipt(receipt)['client_secret'] == new_secret
    assert stat.S_IMODE(receipt.stat().st_mode) == 0o600

    with patch.object(rotation, 'api_request', return_value={'access_token': 'fixture-token',
                                                              'token_type': 'Bearer',
                                                              'scope': 'devices:core auth_keys services'}) as api:
        rotation.verify_new_client(record)
        assert api.call_args.kwargs['basic'] == (new_id, new_secret)
        assert dict(api.call_args.kwargs['body'])['tags'] == rotation.TAG
    with patch.object(rotation, 'api_request', return_value={'access_token': 'fixture-token',
                                                              'token_type': 'Bearer', 'scope': 'devices:core'}):
        try:
            rotation.verify_new_client(record)
            raise AssertionError('Missing Services scope accepted')
        except RuntimeError:
            pass

    values = dict(old)
    versions = {'client_id': 2, 'client_secret': 2}
    writes = []

    def fake_aws(profile, action, *args):
        assert profile == 'homelab'
        if action == 'get-parameter':
            parameter = args[args.index('--name') + 1]
            name = next(key for key, value in rotation.PARAMETERS.items() if value == parameter)
            return {'Parameter': {'Name': parameter, 'Type': 'SecureString',
                                  'ARN': f'arn:aws:ssm:us-west-2:716182248480:parameter{parameter}',
                                  'Version': versions[name], 'Value': values[name]}}
        if action == 'put-parameter':
            path = Path(args[args.index('--cli-input-json') + 1].removeprefix('file://'))
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
            assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
            payload = json.loads(path.read_text())
            assert payload['Type'] == 'SecureString'
            assert payload['KeyId'] == 'alias/aws/ssm'
            assert payload['Name'] in rotation.PARAMETERS.values()
            assert new_secret not in str(args)
            name = next(key for key, value in rotation.PARAMETERS.items() if value == payload['Name'])
            values[name] = payload['Value']
            versions[name] += 1
            writes.append(name)
            return {'Version': versions[name]}
        raise AssertionError(action)

    with patch.object(rotation, 'aws', side_effect=fake_aws), \
            patch.object(rotation, 'current_main', return_value='a' * 40):
        rotation.transfer('homelab', record, receipt, 'a' * 40)
        assert writes == ['client_secret', 'client_id']
        assert rotation.read_receipt(receipt)['phase'] == 'stored'
        rotation.transfer('homelab', record, receipt, 'a' * 40)
        assert writes == ['client_secret', 'client_id']  # retry is idempotent

    # A competing SSM write aborts before replacement.
    values['client_id'] = 'other-client'
    versions['client_id'] += 1
    with patch.object(rotation, 'aws', side_effect=fake_aws):
        try:
            rotation.transfer('homelab', record, receipt, 'a' * 40)
            raise AssertionError('Competing SSM update accepted')
        except RuntimeError:
            pass
    assert writes == ['client_secret', 'client_id']

    checkout = directory / 'checkout'
    checkout.mkdir()

    def git(*args):
        return subprocess.check_output(
            ['git', '-c', 'user.name=Rotation Fixture', '-c', 'user.email=fixture@example.invalid',
             '-c', 'core.hooksPath=/dev/null', *args], cwd=checkout, stderr=subprocess.DEVNULL, text=True,
        ).strip()

    def commit(message):
        git('add', '.')
        git('commit', '--no-gpg-sign', '-m', message)
        return git('rev-parse', 'HEAD')

    contract_files = (rotation.OPERATOR_SECRET, 'clusters/homelab/apps/tailscale/values.yaml', rotation.TAILNET_POLICY,
                      'clusters/homelab/apps/external-secrets/cluster-secret-store.yaml',
                      'IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl')
    for contract in (*contract_files, rotation.ROTATION_HELPER):
        (checkout / contract).parent.mkdir(parents=True, exist_ok=True)
        (checkout / contract).write_bytes((rotation.ROOT / contract).read_bytes())
    git('init', '-b', 'main')
    origin = commit('test: record operator contract')
    record.update(phase='created', revision=origin)
    rotation.save_receipt(receipt, record)
    values.update(old)
    versions.update(client_secret=2, client_id=2)
    writes.clear()

    def advance_main_after_first_write(profile, action, *args):
        response = fake_aws(profile, action, *args)
        if action == 'put-parameter' and writes == ['client_secret']:
            (checkout / 'unrelated.md').write_text('unrelated reviewed change\n')
            commit('docs: merge unrelated work')
        return response

    def resume_api(path, **kwargs):
        if path == '/tailnet/-/keys' and kwargs.get('method', 'GET') == 'GET':
            return {'keys': []}
        assert path == '/oauth/token'
        assert kwargs['basic'] == (new_id, new_secret)
        return {'access_token': 'fixture-token', 'token_type': 'bearer'}

    args = ['rotate', '--api-key-file', str(key_file), '--receipt', str(receipt), '--aws-profile', 'homelab']
    with patch.object(rotation, 'ROOT', checkout), \
            patch.object(rotation, 'current_main', side_effect=lambda: git('rev-parse', 'HEAD')), \
            patch.object(rotation, 'ssm_state', return_value=read_state), \
            patch.object(rotation, 'api_request', side_effect=resume_api), \
            patch.object(rotation, 'aws', side_effect=advance_main_after_first_write), \
            contextlib.redirect_stderr(StringIO()):
        assert rotation.main(args) == 1
    assert writes == ['client_secret']
    assert values == {'client_id': old['client_id'], 'client_secret': new_secret}
    assert rotation.read_receipt(receipt)['phase'] == 'created'

    descendant = git('rev-parse', 'HEAD')
    assert origin != descendant
    with patch.object(rotation, 'ROOT', checkout), \
            patch.object(rotation, 'current_main', return_value=descendant), \
            patch.object(rotation, 'ssm_state', return_value=read_state), \
            patch.object(rotation, 'api_request', side_effect=resume_api), \
            patch.object(rotation, 'aws', side_effect=fake_aws), \
            contextlib.redirect_stdout(StringIO()):
        assert rotation.main(args) == 0
        assert rotation.main(args) == 0  # already stored on the descendant
    assert writes == ['client_secret', 'client_id']
    assert values == {'client_id': new_id, 'client_secret': new_secret}
    assert rotation.read_receipt(receipt)['phase'] == 'stored'
    assert rotation.read_receipt(receipt)['revision'] == origin

    with patch.object(rotation, 'ROOT', checkout), \
            patch.object(rotation, 'ssm_state') as ssm, patch.object(rotation, 'api_request') as api:
        for contract in contract_files:
            path = checkout / contract
            path.write_bytes(path.read_bytes() + b'\n')
            changed = commit('test: change operator contract')
            with patch.object(rotation, 'current_main', return_value=changed):
                try:
                    rotation.preflight(admin_key, 'homelab', receipt)
                    raise AssertionError('Receipt was accepted after a contract change')
                except RuntimeError as error:
                    assert str(error) == 'Operator credential contract changed since the receipt was created'
            git('checkout', '--detach', descendant)
        helper = checkout / rotation.ROTATION_HELPER
        helper.write_text(helper.read_text().replace("'auth_keys', ", '', 1))
        helper_change = commit('test: change operator helper privilege')
        with patch.object(rotation, 'current_main', return_value=helper_change):
            try:
                rotation.preflight(admin_key, 'homelab', receipt)
                raise AssertionError('Receipt was accepted after the helper changed')
            except RuntimeError as error:
                assert str(error) == 'Operator credential helper changed since the receipt was created'
        original_fixture_blob = git('rev-parse', f'{origin}:{rotation.ROTATION_HELPER}')
        with patch.object(rotation, 'ORIGINAL_HELPER_BLOB', original_fixture_blob):
            rotation.check_receipt_revision(record, helper_change)
            for changed in ({'SCOPES': ('devices:core',)}, {'REGION': 'us-east-1'},
                            {'AWS_ACCOUNT': '123456789012'}, {'API': 'https://other.example/'},
                            {'PARAMETERS': {'client_id': '/homelab/tailscale/other-id'}}, {'TAG': 'tag:other'}):
                with patch.multiple(rotation, **changed):
                    try:
                        rotation.check_receipt_revision(record, helper_change)
                        raise AssertionError('Legacy receipt was accepted for a changed operation')
                    except RuntimeError as error:
                        assert str(error) == 'Operator credential helper changed since the receipt was created'
        git('checkout', '--orphan', 'divergent')
        (checkout / 'unrelated.md').write_text('unrelated history\n')
        divergent = commit('test: replace history')
        with (patch.object(rotation, 'current_main', return_value=divergent),
              contextlib.redirect_stderr(StringIO())):
            assert rotation.main(args) == 1
        assert not ssm.called and not api.called

    values.update(old)
    versions.update(client_secret=2, client_id=2)
    writes.clear()
    with patch.object(rotation, 'aws', side_effect=fake_aws), \
            patch.object(rotation, 'current_main', return_value=descendant):
        try:
            rotation.transfer('homelab', record, receipt, origin)
            raise AssertionError('SSM changed after main advanced')
        except RuntimeError as error:
            assert str(error) == 'Main moved before the SSM write'
    assert not writes

    def different_account(profile, action, *args):
        outcome = fake_aws(profile, action, *args)
        outcome['Parameter']['ARN'] = outcome['Parameter']['ARN'].replace('716182248480', '123456789012')
        return outcome

    with patch.object(rotation, 'aws', side_effect=different_account):
        try:
            rotation.transfer('homelab', record, receipt, descendant)
            raise AssertionError('SSM pair in a different AWS account received a write')
        except RuntimeError as error:
            assert str(error) == 'SSM readback failed'
    assert not writes

    # A command failure must discard private stdout/stderr; AWS env cannot steer the profile.
    with patch.dict(rotation.os.environ, {'AWS_ENDPOINT_URL': 'http://invalid',
                                          'AWS_SECRET_ACCESS_KEY': new_secret}), \
            patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 1,
                                                                                      new_secret, new_secret)) as run:
        try:
            rotation.command(['aws', 'ssm', 'get-parameter'])
            raise AssertionError('Failed command accepted')
        except RuntimeError as error:
            assert new_secret not in str(error)
        assert 'AWS_ENDPOINT_URL' not in run.call_args.kwargs['env']
        assert 'AWS_SECRET_ACCESS_KEY' not in run.call_args.kwargs['env']

print('Tailscale operator OAuth rotation containment and resume checks passed')
