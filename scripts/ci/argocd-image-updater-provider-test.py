#!/usr/bin/env python3
"""Exercise actual Kubernetes provider requests against an isolated loopback API.

The fixture supplies discovery/schema/CRUD and a deliberate SSA conflict response;
it does not reimplement provider planning. This proves the real provider preserves
refreshed values, sends non-forced requests, and propagates conflicts. It is not a
substitute for live Kubernetes managed-fields or registry/controller acceptance.
"""
import argparse
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[2]
GROUPS = {'argoproj.io': ('Application', 'applications'),
          'argocd-image-updater.argoproj.io': ('ImageUpdater', 'imageupdaters')}
STRING = {'type': 'string'}
BOOLEAN = {'type': 'boolean'}


def obj(**properties):
    return {'type': 'object', 'properties': properties}


def array(items):
    return {'type': 'array', 'items': items}


def schema():
    metadata = obj(name=STRING, namespace=STRING,
                   labels={'type': 'object', 'additionalProperties': STRING},
                   annotations={'type': 'object', 'additionalProperties': STRING})
    helm = obj(parameters=array(obj(name=STRING, value=STRING, forceString=BOOLEAN)),
               values=STRING, valueFiles=array(STRING))
    jsonnet_variable = obj(name=STRING, value=STRING, code=BOOLEAN)
    jsonnet = obj(extVars=array(jsonnet_variable), tlas=array(jsonnet_variable), libs=array(STRING))
    directory = obj(include=STRING, jsonnet=jsonnet)
    source = obj(repoURL=STRING, targetRevision=STRING, path=STRING, ref=STRING, chart=STRING,
                 helm=helm, kustomize=obj(images=array(STRING), namePrefix=STRING), directory=directory)
    app = obj(apiVersion=STRING, kind=STRING, metadata=metadata,
              spec=obj(project=STRING, source=source, sources=array(source),
                       syncPolicy=obj(automated=obj(allowEmpty=BOOLEAN, enabled=BOOLEAN, prune=BOOLEAN, selfHeal=BOOLEAN)),
                       destination=obj(server=STRING, namespace=STRING, name=STRING)))
    updater = obj(apiVersion=STRING, kind=STRING, metadata=metadata,
                  spec=obj(writeBackConfig=obj(method=STRING),
                           commonUpdateSettings=obj(updateStrategy=STRING, ignoreTags=array(STRING)),
                           applicationRefs=array(obj(namePattern=STRING, useAnnotations={'type': 'boolean'},
                               images=array(obj(alias=STRING, imageName=STRING,
                                   manifestTargets=obj(helm=obj(name=STRING, tag=STRING, spec=STRING),
                                                       kustomize=obj(name=STRING))))))))
    definitions = {"io.k8s.apimachinery.pkg.apis.meta.v1.ObjectMeta": metadata}
    for group, definition in zip(GROUPS, (app, updater)):
        kind, _ = GROUPS[group]
        definition['x-kubernetes-group-version-kind'] = [{'group': group, 'version': 'v1alpha1', 'kind': kind}]
        definitions[group + '.' + kind] = definition
    return {'swagger': '2.0', 'info': {'title': 'Provider regression fixture', 'version': '1'},
            'paths': {}, 'definitions': definitions}


def render_source(manifest):
    spec = manifest['spec']
    return spec['source'] if 'source' in spec else spec['sources'][0]


def images(manifest):
    source = render_source(manifest)
    return source.get('helm', {}).get('parameters', source.get('kustomize', {}).get('images', []))


def set_runtime_image(manifest, reference, *, updater_write=False):
    source = render_source(manifest)
    if source.get('chart'):
        repository, tag = reference.split(':', 1)
        source['helm']['parameters'] = [
            {'name': 'core.image.repository', 'value': repository, 'forceString': True},
            {'name': 'core.image.tag', 'value': tag, 'forceString': True},
        ]
        # The clients serialize a directory differently, but both omit it
        # altogether when the values reference has no manifest path.
        directory = manifest['spec']['sources'][1].get('directory')
        if updater_write:
            if directory is not None:
                directory.pop('jsonnet', None)
        else:
            if directory is not None:
                directory['jsonnet'] = {}
            manifest['spec']['syncPolicy']['automated'].pop('allowEmpty', None)
    elif 'helm' in source:
        source['helm']['parameters'] = [{'name': 'image', 'value': reference}]
    else:
        source['kustomize']['images'] = ['app=' + reference]


def effective_image(manifest):
    overrides = images(manifest)
    current = overrides[0]
    if render_source(manifest).get('chart'):
        pair = {entry['name']: entry['value'] for entry in overrides}
        return pair['core.image.repository'] + ':' + pair['core.image.tag']
    return current['value'] if isinstance(current, dict) else current.split('=', 1)[1]


class API(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(('127.0.0.1', 0), Handler)
        self.objects = {}
        self.requests = []
        self.external_image = None
        self.external_sources = None
        self.conflicts = 0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def respond(self, status, value):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def failure(self, code, reason):
        self.respond(code, {'apiVersion': 'v1', 'kind': 'Status', 'status': 'Failure',
                            'message': reason, 'reason': reason, 'code': code})

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/version':
            return self.respond(200, {'major': '1', 'minor': '34', 'gitVersion': 'v1.34.0'})
        if path == '/api':
            return self.respond(200, {'kind': 'APIVersions', 'apiVersion': 'v1', 'versions': ['v1']})
        if path == '/api/v1':
            return self.respond(200, {'kind': 'APIResourceList', 'apiVersion': 'v1', 'groupVersion': 'v1', 'resources': []})
        if path == '/apis':
            groups = [{'name': group, 'versions': [{'groupVersion': group + '/v1alpha1', 'version': 'v1alpha1'}],
                       'preferredVersion': {'groupVersion': group + '/v1alpha1', 'version': 'v1alpha1'}} for group in GROUPS]
            groups.append({'name': 'apiextensions.k8s.io', 'versions': [{'groupVersion': 'apiextensions.k8s.io/v1', 'version': 'v1'}],
                           'preferredVersion': {'groupVersion': 'apiextensions.k8s.io/v1', 'version': 'v1'}})
            return self.respond(200, {'kind': 'APIGroupList', 'apiVersion': 'v1', 'groups': groups})
        if path == '/apis/apiextensions.k8s.io/v1':
            return self.respond(200, {'kind': 'APIResourceList', 'apiVersion': 'v1',
                'groupVersion': 'apiextensions.k8s.io/v1', 'resources': [{'name': 'customresourcedefinitions',
                'singularName': 'customresourcedefinition', 'namespaced': False, 'kind': 'CustomResourceDefinition', 'verbs': ['get', 'list']}]})
        if path == '/apis/apiextensions.k8s.io/v1/customresourcedefinitions':
            return self.respond(200, {'apiVersion': 'apiextensions.k8s.io/v1', 'kind': 'CustomResourceDefinitionList', 'items': []})
        if path == '/openapi/v2':
            return self.respond(200, schema())
        for group, (kind, plural) in GROUPS.items():
            if path == '/apis/' + group + '/v1alpha1':
                return self.respond(200, {'kind': 'APIResourceList', 'apiVersion': 'v1',
                    'groupVersion': group + '/v1alpha1', 'resources': [{'name': plural, 'singularName': plural[:-1],
                    'namespaced': True, 'kind': kind, 'verbs': ['get', 'list', 'create', 'update', 'patch', 'delete']}]})
        if path in self.server.objects:
            return self.respond(200, self.server.objects[path])
        return self.failure(404, 'NotFound')

    def do_PATCH(self):
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query)
        value = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.requests.append((parsed.path, query, deepcopy(value)))
        assert self.headers['Content-Type'].startswith('application/apply-patch+'), self.headers
        if value['kind'] == 'Application' and self.server.external_image is not None:
            changed = (value['spec'].get('sources') != self.server.external_sources
                       if self.server.external_sources is not None else images(value) != self.server.external_image)
            if changed and query.get('force') != ['true']:
                assert query.get('force') == ['false'], query
                self.server.conflicts += 1
                return self.failure(409, 'Conflict')
        if value['kind'] == 'Application' and query.get('force') == ['true']:
            self.server.external_image = None
            self.server.external_sources = None
        if 'dryRun' not in query:
            self.server.objects[parsed.path] = deepcopy(value)
        return self.respond(200, value)

    def do_DELETE(self):
        path = urlsplit(self.path).path
        self.server.objects.pop(path, None)
        return self.respond(200, {'apiVersion': 'v1', 'kind': 'Status', 'status': 'Success'})


def install_module(target, source):
    for path in target.glob('module-*.tf'):
        path.unlink()
    for path in source.glob('*.tf'):
        (target / ('module-' + path.name)).write_text(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--module-root', type=Path, default=ROOT)
    parser.add_argument('--plugin-dir', type=Path, help='Optional existing signed-provider installation directory')
    args = parser.parse_args()
    modules = args.module_root / 'IaC/terragrunt-catalog/modules'
    shared = modules / 'argocd-application-kubernetes'
    assert 'resource "kubernetes_manifest" "this"' in (shared / 'main.tf').read_text(), 'Application resource not implemented'
    assert shutil.which('tofu'), 'Run in the repository Nix development shell'
    with tempfile.TemporaryDirectory(prefix='image-updater-provider-') as directory:
        scratch = Path(directory)
        api = API()
        thread = Thread(target=api.serve_forever, daemon=True)
        thread.start()
        try:
            for layout, renderer in (('single', 'helm'), ('multi', 'helm'), ('single', 'kustomize'),
                                     ('multi', 'kustomize'), ('companion', 'helm'), ('pathless-companion', 'helm')):
                multi = layout != 'single'
                companion = layout in ('companion', 'pathless-companion')
                case = scratch / (layout + '-' + renderer)
                case.mkdir()
                install_module(case, shared)
                (case / 'provider.tf').write_text('provider "kubernetes" {\n'
                    f'  host = "http://127.0.0.1:{api.server_port}"\n'
                    '}\n')
                env = {key: value for key, value in os.environ.items()
                       if not key.startswith(('KUBE_', 'TF_VAR_'))}

                def run(*command, succeeds=True):
                    result = subprocess.run(['tofu', command[0], '-no-color', *command[1:]], cwd=case, env=env,
                                            capture_output=True, text=True, timeout=90, check=False)
                    assert (result.returncode == 0) is succeeds, result.stdout + result.stderr
                    return result.stdout + result.stderr

                def check_registration(plan, existing_only=False):
                    path = case / 'registration-plan.json'
                    path.write_text(json.dumps(plan))
                    result = subprocess.run([sys.executable, '-I', str(args.module_root /
                        'scripts/ci/argocd-registration-plan-check.py'), '--existing-only',
                        str(existing_only).lower(), str(path)], check=False, capture_output=True, text=True)
                    assert result.returncode == 0, result.stderr + json.dumps(plan["resource_changes"])

                init = ['init', '-input=false']
                if args.plugin_dir:
                    init.append('-plugin-dir=' + str(args.plugin_dir.resolve()))
                run(*init)
                providers = run('providers')
                assert 'hashicorp/kubernetes' in providers and '3.2.1' in providers, providers
                name = 'fixture-' + case.name
                setting = 'values' if renderer == 'helm' else 'namePrefix'
                before = 'replicaCount: 1' if renderer == 'helm' else 'before-'
                after = 'replicaCount: 2' if renderer == 'helm' else 'after-'
                collection = 'parameters' if renderer == 'helm' else 'images'
                source_path = 'clusters/homelab/apps/fixture'
                values_path = source_path + '/values.yaml'
                source = {'repoURL': 'https://example.invalid/repo', 'targetRevision': 'main',
                          'path': source_path, renderer: {setting: before}}
                manifest = {'apiVersion': 'argoproj.io/v1alpha1', 'kind': 'Application',
                            'metadata': {'name': name, 'namespace': 'argocd'},
                            'spec': {'project': 'default', 'destination': {'server': 'https://kubernetes.default.svc', 'namespace': 'fixture'}}}
                manifest['spec'].update({'sources': [source, {'repoURL': 'https://example.invalid/values',
                    'targetRevision': 'main', 'ref': 'values'}]} if multi else {'source': source})
                if companion:
                    source.update(repoURL='https://helm.example.invalid', path='.', chart='fixture', targetRevision='1.2.3')
                    source['helm']['valueFiles'] = [f'$values/{values_path}']
                    values_source = {'repoURL': 'https://github.com/Stuhlmuller/homelab', 'targetRevision': 'main'}
                    values_ref = {**values_source, 'ref': 'values'}
                    if layout == 'companion':
                        values_ref.update(path='.', directory={'include': '.argocd-values-ref-placeholder.yaml'})
                    manifest['spec']['sources'][1:] = [
                        values_ref, {**values_source, 'path': source_path},
                    ]
                    manifest['spec']['syncPolicy'] = {
                        'automated': {'allowEmpty': False, 'enabled': False, 'prune': True, 'selfHeal': True},
                    }
                source_revision = source['targetRevision']
                enrollment = {'paused': False, 'images': [{'alias': 'app', 'image_name': 'example.invalid/app:stable',
                    'source_paths': [values_path],
                    renderer: {'spec': 'image'} if renderer == 'helm' else {'name': 'app'}}]}
                if companion:
                    enrollment['images'][0]['helm'] = {'name': 'core.image.repository', 'tag': 'core.image.tag'}
                config = {'manifest': manifest, 'image_update': enrollment}

                def save():
                    encoded = json.dumps(config)
                    assert 'sha256:' not in encoded, 'Resolved digests must stay outside configuration'
                    (case / 'terraform.tfvars.json').write_text(encoded)

                app_path = f'/apis/argoproj.io/v1alpha1/namespaces/argocd/applications/{name}'
                updater_path = f'/apis/argocd-image-updater.argoproj.io/v1alpha1/namespaces/argocd/imageupdaters/{name}'
                save()
                run('apply', '-auto-approve', '-input=false')
                assert app_path in api.objects and updater_path in api.objects
                subprocess.run(['tofu', 'state', 'mv', '-no-color',
                                'kubernetes_manifest.image_updater[0]', 'kubernetes_manifest.image_updater'],
                               cwd=case, env=env, capture_output=True, text=True, check=True)
                run('plan', '-input=false', '-out=module-move.plan')
                migration = json.loads(subprocess.check_output(
                    ['tofu', 'show', '-json', 'module-move.plan'], cwd=case, env=env, text=True))
                assert {change['address']: change['change']['actions'] for change in migration['resource_changes']} == {
                    'kubernetes_manifest.this': ['no-op'], 'kubernetes_manifest.image_updater[0]': ['no-op'],
                }
                moved = next(change for change in migration['resource_changes']
                             if change['address'] == 'kubernetes_manifest.image_updater[0]')
                assert moved['previous_address'] == 'kubernetes_manifest.image_updater'
                check_registration(migration, existing_only=True)
                run('apply', '-input=false', 'module-move.plan')
                if layout == 'pathless-companion':
                    for updater_write, digit in ((False, 'd'), (True, 'e')):
                        digest = 'example.invalid/app:stable@sha256:' + digit * 64
                        for edit in ('metadata', 'auto-sync'):
                            live = api.objects[app_path]
                            set_runtime_image(live, digest, updater_write=updater_write)
                            assert ('allowEmpty' in live['spec']['syncPolicy']['automated']) is updater_write
                            assert live['spec']['sources'][1] == values_ref
                            api.external_image = deepcopy(images(live))
                            api.external_sources = deepcopy(live['spec']['sources'])
                            if edit == 'metadata':
                                manifest['metadata']['labels'] = {'fixture': digit}
                            else:
                                automated = manifest['spec']['syncPolicy']['automated']
                                automated['enabled'] = not automated['enabled']
                            save()
                            start = len(api.requests)
                            run('apply', '-auto-approve', '-input=false')
                            query, sent = [(query, body) for path, query, body in api.requests[start:]
                                           if path == app_path and 'dryRun' not in query][-1]
                            assert query.get('force') == ['false'], query
                            assert sent['spec']['sources'] == api.external_sources, sent['spec']['sources']
                            assert sent['spec']['sources'][1] == values_ref
                            assert images(sent) == api.external_image and effective_image(api.objects[app_path]) == digest
                            assert sent['spec']['syncPolicy']['automated'] == manifest['spec']['syncPolicy']['automated']
                            assert api.objects[app_path]['spec']['sources'][1] == values_ref
                    print(f'{name}: CLI and updater writes preserve pathless values and the digest across metadata and auto-sync edits')
                live = api.objects[app_path]
                digest_b = 'example.invalid/app:stable@sha256:' + 'b' * 64
                set_runtime_image(live, digest_b)
                api.external_image = deepcopy(images(live))
                api.external_sources = deepcopy(live['spec'].get('sources'))
                if companion:
                    run('plan', '-input=false', '-out=typed-defaults.plan')
                    plan = json.loads(subprocess.check_output(['tofu', 'show', '-json', 'typed-defaults.plan'],
                                                             cwd=case, env=env, text=True))
                    planned = next(change['change'] for change in plan['resource_changes']
                                   if change['address'] == 'kubernetes_manifest.this')
                    assert planned['actions'] == ['update'], planned['actions']
                    planned_sources = planned['after']['object']['spec']['sources']
                    assert planned_sources[0]['helm']['parameters'] == images(live), planned_sources[0]['helm']
                    try:
                        run('apply', '-input=false', 'typed-defaults.plan')
                    except AssertionError as error:
                        sent = next(body for path, _, body in reversed(api.requests) if path == app_path)
                        assert images(sent) == images(live), sent['spec']['sources'][0]['helm']
                        raise AssertionError(f"Tracked Helm parameters survived the plan. "
                                             f"Provider sent directory {sent['spec']['sources'][1].get('directory')}.") from error
                    accepted = api.objects[app_path]['spec']
                    assert accepted['sources'] == api.external_sources, accepted['sources']
                    assert accepted['syncPolicy']['automated']['allowEmpty'] is False
                    print(f'{name}: typed sources and both Helm parameters preserved while restoring allowEmpty=false')
                unchanged = run('plan', '-input=false', '-detailed-exitcode')
                assert 'No changes' in unchanged, unchanged
                manifest['metadata']['labels'] = {'fixture': 'changed'}
                if not multi:
                    source[renderer][setting] = after
                    source['targetRevision'] = 'release'
                manifest['spec']['destination']['namespace'] = 'fixture-updated'
                enrollment['images'][0]['image_name'] = 'example.invalid/app:release'
                save()
                run('apply', '-auto-approve', '-input=false')
                assert effective_image(api.objects[app_path]) == digest_b
                assert render_source(api.objects[app_path])['targetRevision'] == source['targetRevision']
                assert render_source(api.objects[app_path])[renderer][setting] == source[renderer][setting]
                if multi:
                    assert api.objects[app_path]['spec']['sources'][1:] == api.external_sources[1:]
                assert api.objects[app_path]['spec']['destination']['namespace'] == 'fixture-updated'
                assert api.objects[updater_path]['spec']['applicationRefs'][0]['images'][0]['imageName'].endswith(':release')
                if multi:
                    # Argo CD's sources list is atomic. Non-forced source edits
                    # require the explicit ownership handoff, even with digest B.
                    source['targetRevision'] = 'release'
                    source[renderer][setting] = after
                    save()
                    conflict = run('apply', '-auto-approve', '-input=false', succeeds=False)
                    assert 'Conflict' in conflict and effective_image(api.objects[app_path]) == digest_b
                    source['targetRevision'] = source_revision
                    source[renderer][setting] = before
                manifest['metadata']['labels']['fixture'] = 'race'
                save()
                run('plan', '-input=false', '-out=race.plan')
                digest_c = 'example.invalid/app:release@sha256:' + 'c' * 64
                set_runtime_image(api.objects[app_path], digest_c)
                api.external_image = deepcopy(images(api.objects[app_path]))
                api.external_sources = deepcopy(api.objects[app_path]['spec'].get('sources'))
                failed = run('apply', '-input=false', 'race.plan', succeeds=False)
                assert 'Conflict' in failed and api.conflicts > 0, failed
                assert effective_image(api.objects[app_path]) == digest_c
                # Pause and reconcile, then explicitly hand ownership back to default.
                enrollment['paused'] = True
                save()
                run('apply', '-auto-approve', '-input=false')
                assert api.objects[updater_path]['spec']['commonUpdateSettings']['ignoreTags'] == ['*']
                config.pop('image_update')
                # An override never present in configuration can remain in
                # object state during a paused source-edit handoff. Inspect
                # the real default provider payload; do not inject a digest.
                source[renderer][setting] = after
                source['targetRevision'] = 'release'
                save()
                run('plan', '-input=false', '-out=source-edit.plan')
                source_plan = json.loads(subprocess.check_output(['tofu', 'show', '-json', 'source-edit.plan'], cwd=case, env=env, text=True))
                source_changes = {change['address']: change['change']['actions'] for change in source_plan['resource_changes']}
                assert source_changes['kubernetes_manifest.this'] == ['update'], source_changes
                check_registration(source_plan)
                run('apply', '-input=false', 'source-edit.plan')
                assert effective_image(api.objects[app_path]) == digest_c, api.requests[-1]
                assert updater_path not in api.objects
                assert render_source(api.objects[app_path])['targetRevision'] == 'release'
                # The standalone proxy has a digest and an enable switch.
                # Exercise a second edit after the default-mode handoff.
                if renderer == 'helm' and not companion:
                    live = api.objects[app_path]
                    overrides = [
                        {'name': 'image.digest', 'value': 'sha256:' + 'e' * 64},
                        {'name': 'enabled', 'value': 'true'},
                    ]
                    render_source(live)['helm']['parameters'] = deepcopy(overrides)
                    api.external_image = deepcopy(overrides)
                    api.external_sources = deepcopy(live['spec'].get('sources'))
                    source['targetRevision'] = 'maintenance'
                    save()
                    run('apply', '-auto-approve', '-input=false')
                    assert render_source(api.objects[app_path])['targetRevision'] == 'maintenance'
                    assert images(api.objects[app_path]) == overrides
                    assert updater_path not in api.objects
                    source['targetRevision'] = 'release'
                    set_runtime_image(api.objects[app_path], digest_c)
                    api.external_image = deepcopy(images(api.objects[app_path]))
                    api.external_sources = deepcopy(api.objects[app_path]['spec'].get('sources'))
                    save()
                    run('apply', '-auto-approve', '-input=false')
                    assert effective_image(api.objects[app_path]) == digest_c
                config['image_update'] = enrollment
                save()
                run('plan', '-input=false', '-out=reenroll.plan')
                reenroll = json.loads(subprocess.check_output(['tofu', 'show', '-json', 'reenroll.plan'], cwd=case, env=env, text=True))
                check_registration(reenroll, existing_only=True)
                run('apply', '-input=false', 'reenroll.plan')
                assert effective_image(api.objects[app_path]) == digest_c
                assert updater_path in api.objects
                config.pop('image_update')
                source[renderer][collection] = []
                source[renderer][setting] = after
                source['targetRevision'] = 'release'
                save()
                run('plan', '-input=false', '-out=handoff.plan')
                planned = json.loads(subprocess.check_output(['tofu', 'show', '-json', 'handoff.plan'], cwd=case, env=env, text=True))
                changes = {change['address']: change['change']['actions'] for change in planned['resource_changes']}
                assert changes['kubernetes_manifest.this'] == ['update'], changes
                assert changes['kubernetes_manifest.image_updater[0]'] == ['delete'], changes
                check_registration(planned)
                run('apply', '-input=false', 'handoff.plan')
                assert images(api.objects[app_path]) == [] and updater_path not in api.objects
                assert render_source(api.objects[app_path])['targetRevision'] == 'release'
                # Recreate a missing Application from mutable bootstrap configuration.
                api.objects.pop(app_path)
                config['image_update'] = enrollment
                source[renderer].pop(collection)
                save()
                run('apply', '-auto-approve', '-input=false')
                assert images(api.objects[app_path]) == []
                assert api.objects[updater_path]['spec']['applicationRefs'][0]['images'][0]['imageName'].endswith(':release')
                print(f'{name}: digest preservation, selector, conflict, pause, handoff and recreation passed')
            print(f'Actual kubernetes provider 3.2.1: {len(api.requests)} captured apply requests; {api.conflicts} non-forced conflicts')
        finally:
            api.shutdown()
            api.server_close()
            thread.join(timeout=5)


if __name__ == '__main__':
    main()
