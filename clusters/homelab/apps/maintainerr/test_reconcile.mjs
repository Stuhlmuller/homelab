import assert from 'node:assert/strict';
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { reconcile, reconcilePlex, validateCollections } from './reconcile_and_backup.mjs';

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

test('Plex reconciles the local TLS connection without writing the token', async () => {
  const settings = { media_server_type: 'plex', plex_auth_token: 'masked', plex_machine_id: 'qnap' };
  const connection = { useSsl: true, port: 32400, ip: '10-1-0-2.server.plex.direct', name: 'Plex', machineId: 'qnap' };
  const changes = [];
  const api = {
    async call(method, endpoint, data) {
      if (method === 'PATCH' && endpoint === '/api/settings') {
        changes.push(data);
        Object.assign(settings, data, { plex_hostname: connection.ip });
      }
      if (endpoint === '/api/settings') return settings;
      if (endpoint === '/api/media-server') return { machineId: 'qnap' };
      if (endpoint === '/api/media-server/libraries') return [{ id: '1', type: 'movie' }];
      assert.fail(`Unexpected ${method} ${endpoint}`);
    },
  };

  assert.equal(await reconcilePlex(api, connection), 1);
  assert.equal(await reconcilePlex(api, connection), 1);
  assert.deepEqual(changes, [{
    media_server_type: 'plex',
    plex_name: 'Plex',
    plex_hostname: 'https://10-1-0-2.server.plex.direct',
    plex_port: 32400,
    plex_ssl: 1,
    plex_machine_id: 'qnap',
    plex_manual_mode: 0,
  }]);
  await assert.rejects(reconcilePlex(api, { ...connection, useSsl: false }), /Missing or invalid QNAP Plex HTTPS connection/);
  await assert.rejects(reconcilePlex(api, { ...connection, machineId: 'other' }), /select different Plex servers/);
  assert.equal(changes.length, 1);
});
