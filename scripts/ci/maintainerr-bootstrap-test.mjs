#!/usr/bin/env node
import test from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { copyFile, mkdtemp, mkdir, writeFile, rm, symlink } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { Api, SafeError, validateCollections, reconcile, readArrKey } from '../../clusters/homelab/apps/maintainerr/bootstrap.mjs';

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
  assert.match(result.stderr, /Usage: bootstrap.mjs reconcile\|verify\|backup/);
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
