import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { reconcile, validateCollections } from './reconcile_and_backup.mjs';

test('reconciliation tests and saves Seerr only when its settings drift', async (t) => {
  const config = await mkdtemp(path.join(tmpdir(), 'maintainerr-test-'));
  t.after(() => rm(config, { recursive: true, force: true }));
  for (const app of ['sonarr', 'radarr']) {
    await mkdir(path.join(config, app));
    await writeFile(path.join(config, app, 'config.xml'), '<Config><ApiKey>fixture</ApiKey></Config>');
  }
  const seerrKey = path.join(config, 'seerr-api-key');
  await writeFile(seerrKey, 'fixture');

  const arr = new Map();
  const seerrRequests = [];
  let tested = false;
  let seerr = { url: 'http://old.example:5055', api_key: 'old' };
  const api = {
    async call(method, endpoint, data) {
      if (endpoint === '/api/collections') return [];
      if (endpoint === '/api/settings') {
        return { media_server_type: 'plex', download_client_type: null, download_client_delete_data: false };
      }
      if (endpoint.endsWith('/seerr')) {
        seerrRequests.push([method, endpoint]);
        if (endpoint.includes('/test/')) return { status: tested ? 'OK' : 'NOK' };
        if (method === 'POST') seerr = data;
        return seerr;
      }
      if (endpoint.includes('/test/')) return { status: 'OK' };
      if (method === 'GET') return arr.has(endpoint) ? [arr.get(endpoint)] : [];
      arr.set(endpoint.replace(/\/1$/, ''), { ...data, id: 1 });
    },
  };

  await assert.rejects(reconcile(api, config, seerrKey), /Seerr connection test did not succeed/);
  assert.deepEqual(seerrRequests, [['POST', '/api/settings/test/seerr']]);
  tested = true;
  await reconcile(api, config, seerrKey);
  assert.equal(seerr.url, 'http://seerr.media.svc.cluster.local:5055');
  assert.equal(seerr.api_key, 'fixture');
  await reconcile(api, config, seerrKey);
  assert.equal(seerrRequests.filter(([method, endpoint]) => method === 'POST' && endpoint === '/api/settings/seerr').length, 1);
});

test('collection validation rejects malformed collections and Seerr removal', () => {
  assert.throws(() => validateCollections([null]), /Unexpected collection entry/);
  assert.throws(() => validateCollections([{ arrAction: 4, forceSeerr: true }]), /prohibited external side effect/);
});
