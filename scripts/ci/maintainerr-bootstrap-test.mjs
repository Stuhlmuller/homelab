#!/usr/bin/env node
import test from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import { copyFile, mkdtemp, mkdir, readFile, readdir, rm, symlink, utimes, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Api, SafeError, backup, validateCollections, reconcile, readArrKey } from '../../clusters/homelab/apps/maintainerr/bootstrap.mjs';

test('entrypoint runs through Kubernetes projected ConfigMap symlinks', async t => {
  const root = await mkdtemp(path.join(os.tmpdir(), 'maintainerr-projection-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  await mkdir(path.join(root, '..timestamp'));
  await copyFile(new URL('../../clusters/homelab/apps/maintainerr/bootstrap.mjs', import.meta.url),
    path.join(root, '..timestamp/bootstrap.mjs'));
  await symlink('..timestamp', path.join(root, '..data'));
  await symlink('..data/bootstrap.mjs', path.join(root, 'bootstrap.mjs'));
  const result = spawnSync(process.execPath, [path.join(root, 'bootstrap.mjs'), 'unsupported'], { encoding: 'utf8' });
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Usage: bootstrap.mjs reconcile\|verify\|backup\|initial-backup/);
});

class FakeDatabase {
  async backup(filename) {
    await writeFile(filename, 'verified snapshot');
  }
  pragma() {
    return 'ok';
  }
  close() {}
}

for (const prune of [false, true]) {
  test(`${prune ? 'scheduled' : 'initial'} backup handles aged archives according to retention mode`, async t => {
    const root = await mkdtemp(path.join(os.tmpdir(), 'maintainerr-backup-'));
    const mask = process.umask();
    t.after(async () => {
      process.umask(mask);
      await rm(root, { recursive: true, force: true });
    });
    t.mock.timers.enable({ apis: ['Date'], now: new Date('2026-12-14T12:00:00Z') });
    const aged = '20261124T120000Z.sqlite';
    const fresh = '20261213T120000Z.sqlite';
    const partial = aged + '.partial';
    const current = '20261214T120000Z.sqlite';
    const oldTime = new Date('2026-11-24T12:00:00Z');
    for (const name of [aged, partial, fresh]) {
      await writeFile(path.join(root, name), name);
    }
    await utimes(path.join(root, aged), oldTime, oldTime);
    await utimes(path.join(root, partial), oldTime, oldTime);
    await utimes(path.join(root, fresh), new Date(), new Date());

    const options = prune ? { Database: FakeDatabase } : { prune: false, Database: FakeDatabase };
    await backup(root, root, options);
    const expected = prune ? [partial, fresh, current] : [aged, partial, fresh, current];
    assert.deepEqual((await readdir(root)).sort(), expected);
    assert.equal(await readFile(path.join(root, current), 'utf8'), 'verified snapshot');
    for (const name of expected.filter(name => name !== current)) {
      assert.equal(await readFile(path.join(root, name), 'utf8'), name);
    }

    if (!prune) {
      await writeFile(path.join(root, current), 'existing archive');
      await assert.rejects(backup(root, root, options), /initial backup archive already exists/);
      assert.equal(await readFile(path.join(root, current), 'utf8'), 'existing archive');
      assert.deepEqual((await readdir(root)).sort(), expected);
      await rm(path.join(root, current));
      await writeFile(path.join(root, current + '.partial'), 'interrupted');
      await assert.rejects(backup(root, root, options), /initial backup archive already exists/);
      assert.equal(await readFile(path.join(root, current + '.partial'), 'utf8'), 'interrupted');
    }
  });
}

test('rendered backup workloads use distinct tokenless identities under the shared deny policy', () => {
  const overlay = fileURLToPath(new URL('../../clusters/homelab/apps/maintainerr', import.meta.url));
  const rendered = execFileSync('kubectl', ['kustomize', overlay]);
  const resources = JSON.parse(execFileSync('yq', ['eval-all', '-o=json', '[.]', '-'], {
    input: rendered,
    encoding: 'utf8',
  }));
  const find = (kind, name) => resources.find(resource => resource.kind === kind && resource.metadata.name === name);
  const policy = find('NetworkPolicy', 'maintainerr-config-backup');
  assert.equal(policy.metadata.namespace, 'media');
  assert.deepEqual(policy.spec.podSelector, {
    matchLabels: { 'app.kubernetes.io/name': 'maintainerr-config-backup' },
  });
  assert.deepEqual(new Set(policy.spec.policyTypes), new Set(['Ingress', 'Egress']));
  assert.deepEqual(policy.spec.ingress ?? [], []);
  assert.deepEqual(policy.spec.egress ?? [], []);

  const cron = find('CronJob', 'maintainerr-config-backup');
  const hook = find('Job', 'maintainerr-initial-backup');
  assert.equal(hook.metadata.annotations['argocd.argoproj.io/hook'], 'PostSync');
  assert.equal(hook.metadata.annotations['argocd.argoproj.io/hook-delete-policy'], 'BeforeHookCreation');
  for (const [workload, pod, command] of [
    [cron, cron.spec.jobTemplate.spec.template, 'backup'],
    [hook, hook.spec.template, 'initial-backup'],
  ]) {
    const name = workload.metadata.name;
    const account = find('ServiceAccount', name);
    assert.equal(workload.metadata.namespace, 'media');
    assert.equal(account.metadata.namespace, 'media');
    assert.equal(account.metadata.annotations['argocd.argoproj.io/sync-wave'], '-2');
    assert.equal(account.automountServiceAccountToken, false);
    assert.equal(pod.spec.serviceAccountName, name);
    assert.equal(pod.spec.automountServiceAccountToken, false);
    assert.equal(pod.metadata.labels['app.kubernetes.io/name'], 'maintainerr-config-backup');
    assert.deepEqual(pod.spec.containers[0].command, ['node', '/bootstrap/bootstrap.mjs', command]);
    assert.ok(!resources.some(resource => resource.subjects?.some(subject =>
      subject.kind === 'ServiceAccount' && subject.name === name)));
  }
});

class FakeApi {
  constructor(collections = []) {
    this.collections = collections;
    this.settings = { download_client_type: null, download_client_delete_data: false, media_server_type: null };
    this.entries = { sonarr: [], radarr: [] };
    this.calls = [];
  }
  async call(method, endpoint, data) {
    this.calls.push([method, endpoint, data]);
    if (endpoint === '/api/collections') return this.collections;
    if (endpoint === '/api/settings') {
      if (method === 'PATCH') {
        if (this.settings.media_server_type === 'plex' && !this.settings.plex_auth_token &&
            Object.keys(data).some(key => key.startsWith('plex_'))) {
          throw new SafeError('Plex authentication is required before connection settings');
        }
        Object.assign(this.settings, data);
      }
      return this.settings;
    }
    if (endpoint.startsWith('/api/settings/test/')) return { code: 1, status: 'OK' };
    const [app, id] = endpoint.slice('/api/settings/'.length).split('/');
    const list = this.entries[app];
    if (method === 'GET') return list;
    if (method === 'POST') list.push({ id: list.length + 1, ...data });
    if (method === 'PUT') Object.assign(list.find(item => String(item.id) === id), data);
    return { code: 1, status: 'OK' };
  }
}

async function fixtures(t) {
  const root = await mkdtemp(path.join(os.tmpdir(), 'maintainerr-test-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  for (const app of ['sonarr', 'radarr']) {
    await mkdir(path.join(root, app));
    await writeFile(path.join(root, app, 'config.xml'), '<Config><ApiKey>private123</ApiKey></Config>');
  }
  return root;
}

test('idempotent Arr wiring preserves media and does not create collection/rule actions', async t => {
  const root = await fixtures(t);
  const api = new FakeApi();
  assert.deepEqual(await reconcile(api, root), { mediaServerSelected: false });
  await reconcile(api, root);
  assert.equal(api.entries.sonarr.length, 1);
  assert.equal(api.entries.radarr.length, 1);
  assert.equal(api.settings.download_client_type, null);
  assert.equal(api.settings.download_client_delete_data, false);
  assert.ok(api.calls.every(([method, endpoint]) => method === 'GET' || endpoint.startsWith('/api/settings')));
  assert.ok(api.calls.every(([method]) => method !== 'DELETE'));
});

test('unsafe or omitted action blocks all writes before granting Arr credentials', async t => {
  const root = await fixtures(t);
  for (const arrAction of [undefined, 0, 1, 2, 3, 5, 6, 7]) {
    const api = new FakeApi([{ arrAction }]);
    await assert.rejects(reconcile(api, root), /only Do Nothing/);
    assert.ok(api.calls.every(([method]) => method === 'GET'));
  }
});

test('Arr setup succeeds with Plex selected but not authenticated and preserves connection settings', async t => {
  const root = await fixtures(t);
  const api = new FakeApi();
  Object.assign(api.settings, { media_server_type: 'plex', plex_auth_token: null, plex_hostname: 'plex.example.invalid' });
  assert.deepEqual(await reconcile(api, root), { mediaServerSelected: true });
  assert.equal(api.entries.sonarr.length, 1);
  assert.equal(api.entries.radarr.length, 1);
  assert.equal(api.settings.plex_hostname, 'plex.example.invalid');
  assert.equal(api.settings.plex_auth_token, null);
  assert.ok(api.calls.filter(([method, endpoint]) => method === 'PATCH' && endpoint === '/api/settings')
    .every(([, , data]) => Object.keys(data).every(key => !key.startsWith('plex_'))));
});

test('Do Nothing also rejects external metadata and file cleanup side effects', () => {
  const safe = { arrAction: 4, keepInMaintainerrOnly: true };
  assert.doesNotThrow(() => validateCollections([safe]));
  for (const field of ['cleanupLeftoverFolders', 'forceSeerr', 'forceOmbi', 'tagInArr', 'overlayEnabled']) {
    assert.throws(() => validateCollections([{ ...safe, [field]: true }]), /prohibited/);
  }
  assert.throws(() => validateCollections([{ arrAction: 4 }]), /inside Maintainerr/);
});

test('duplicate API keys and managed servers fail closed', async t => {
  const root = await fixtures(t);
  const filename = path.join(root, 'sonarr/config.xml');
  await writeFile(filename, '<Config><ApiKey>one</ApiKey><ApiKey>two</ApiKey></Config>');
  await assert.rejects(readArrKey(filename), /ambiguous/);
  const api = new FakeApi();
  api.entries.sonarr = [{ serverName: 'homelab-sonarr', id: 1 }, { serverName: 'homelab-sonarr', id: 2 }];
  await assert.rejects(reconcile(api, root), /Duplicate/);
});

test('HTTP 200 application failure and HTTP failure never expose private response', async () => {
  const secret = randomUUID();
  for (const response of [
    { ok: true, json: async () => ({ status: 'NOK', code: 0, message: secret }) },
    { ok: false, status: 500, json: async () => ({ message: secret }) },
  ]) {
    const api = new Api('http://example.invalid', async () => response);
    await assert.rejects(api.call('POST', '/api/settings/test/sonarr', { apiKey: secret }), error => {
      assert.ok(error instanceof SafeError);
      assert.ok(!error.message.includes(secret));
      return true;
    });
  }
});
