#!/usr/bin/env node
/** Maintainerr 3.33.0 bootstrap. Never creates rules or deletes media. */
import { readFile, writeFile, mkdir, chmod, readdir, lstat, stat, rename, unlink } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

export const BASE = 'http://maintainerr.media.svc.cluster.local:6246';
export const DO_NOTHING = 4;
const SEERR_KEY = '/credentials/seerr-api-key';
const PLEX_CONNECTION = '/credentials/plex-connection.json';

export class SafeError extends Error {}

export class Api {
  constructor(base = BASE, fetcher = fetch) {
    this.base = base;
    this.fetcher = fetcher;
  }
  async call(method, endpoint, data) {
    let response;
    try {
      response = await this.fetcher(this.base + endpoint, {
        method,
        headers: { 'Content-Type': 'application/json' },
        body: data === undefined ? undefined : JSON.stringify(data),
        signal: AbortSignal.timeout(30000),
        redirect: 'error',
      });
    } catch {
      throw new SafeError('Maintainerr API connection failed');
    }
    if (!response.ok) {
      throw new SafeError(`Maintainerr API ${method} ${endpoint}: HTTP ${response.status}`);
    }
    const result = await response.json();
    if (result?.status === 'NOK' || result?.code === 0) {
      // Never print upstream response bodies: they can include credentials.
      throw new SafeError(`Maintainerr API ${method} ${endpoint}: operation rejected`);
    }
    return result;
  }
}

export function validateCollections(collections) {
  if (!Array.isArray(collections)) throw new SafeError('Unexpected collection response');
  for (const item of collections) {
    if (!item || typeof item !== 'object') throw new SafeError('Unexpected collection entry');
    if (item.arrAction !== DO_NOTHING) {
      throw new SafeError('Unsafe collection action: only Do Nothing is permitted');
    }
    if (item.cleanupLeftoverFolders || item.forceSeerr || item.forceOmbi || item.tagInArr || item.overlayEnabled) {
      throw new SafeError('Collection contains a prohibited external side effect');
    }
    if (item.keepInMaintainerrOnly !== true) {
      throw new SafeError('Collections must stay inside Maintainerr');
    }
  }
}

export async function readArrKey(filename) {
  const xml = await readFile(filename, 'utf8');
  const keys = [...xml.matchAll(/<ApiKey>\s*([A-Za-z0-9]+)\s*<\/ApiKey>/g)];
  if (keys.length !== 1) throw new SafeError('Missing or ambiguous Arr API key');
  return keys[0][1];
}

export async function verify(api = new Api()) {
  validateCollections(await api.call('GET', '/api/collections'));
  const settings = await api.call('GET', '/api/settings');
  if (settings.download_client_type !== null || settings.download_client_delete_data !== false) {
    throw new SafeError('Download-client deletion must remain disabled');
  }
  return { mediaServerType: settings.media_server_type };
}

export async function reconcile(api = new Api(), arr = '/arr', seerrKeyFile = SEERR_KEY) {
  // Inspect existing actions before granting additional Arr connectivity.
  validateCollections(await api.call('GET', '/api/collections'));
  await api.call('PATCH', '/api/settings', {
    applicationTitle: 'Maintainerr',
    download_client_type: null,
    download_client_delete_data: false,
  });
  await verify(api);
  for (const [app, port] of [['sonarr', 8989], ['radarr', 7878]]) {
    const endpoint = '/api/settings/' + app;
    const entries = await api.call('GET', endpoint);
    if (!Array.isArray(entries)) throw new SafeError('Unexpected Arr settings response');
    const name = 'homelab-' + app;
    const matches = entries.filter(item => item.serverName === name);
    if (matches.length > 1) throw new SafeError('Duplicate managed Arr integration');
    const desired = {
      serverName: name,
      url: `http://${app}.media.svc.cluster.local:${port}`,
      apiKey: await readArrKey(path.join(arr, app, 'config.xml')),
      tagExclusions: false,
      untagOnUnexclude: false,
    };
    await api.call('POST', '/api/settings/test/' + app, desired);
    const desiredFields = Object.entries(desired);
    if (desiredFields.every(([key, value]) => matches[0]?.[key] === value)) continue;
    await api.call(matches.length ? 'PUT' : 'POST',
      matches.length ? endpoint + '/' + matches[0].id : endpoint, desired);
    const saved = await api.call('GET', endpoint);
    if (!Array.isArray(saved)) throw new SafeError('Unexpected Arr settings response');
    const managed = saved.filter(item => item.serverName === name);
    if (managed.length !== 1 || !desiredFields.every(([key, value]) => managed[0][key] === value)) {
      throw new SafeError('Arr integration readback failed');
    }
  }

  const api_key = await readFile(seerrKeyFile, 'utf8');
  if (!api_key.trim()) throw new SafeError('Seerr API key is empty');
  const seerr = { url: 'http://seerr.media.svc.cluster.local:5055', api_key };
  const test = await api.call('POST', '/api/settings/test/seerr', seerr);
  if (test?.status !== 'OK') throw new SafeError('Seerr connection test did not succeed');
  const current = await api.call('GET', '/api/settings/seerr');
  if (current?.url !== seerr.url || current.api_key !== seerr.api_key) {
    await api.call('POST', '/api/settings/seerr', seerr);
    const saved = await api.call('GET', '/api/settings/seerr');
    if (saved?.url !== seerr.url || saved.api_key !== seerr.api_key) {
      throw new SafeError('Seerr integration readback failed');
    }
  }
  return verify(api);
}

export async function reconcilePlex(api, connection) {
  const current = await api.call('GET', '/api/settings');
  if (!current?.plex_auth_token) throw new SafeError('Plex account authentication is required');
  if (current.media_server_type && current.media_server_type !== 'plex') {
    throw new SafeError('A different media server type is active');
  }
  if (connection?.useSsl !== true || connection.port !== 32400 ||
    typeof connection.ip !== 'string' || !/^10-1-0-2\.[a-z0-9-]+\.plex\.direct$/.test(connection.ip) ||
    typeof connection.name !== 'string' || !connection.name.trim() ||
    typeof connection.machineId !== 'string' || !connection.machineId.trim()) {
    throw new SafeError('Missing or invalid QNAP Plex HTTPS connection in Seerr');
  }
  if (current.plex_machine_id && current.plex_machine_id !== connection.machineId) {
    throw new SafeError('Seerr and Maintainerr select different Plex servers');
  }

  const desired = {
    media_server_type: 'plex',
    plex_name: connection.name,
    plex_hostname: connection.ip,
    plex_port: connection.port,
    plex_ssl: 1,
    plex_machine_id: connection.machineId,
    plex_manual_mode: 0,
  };
  const fields = Object.entries(desired);
  if (!fields.every(([key, value]) => current[key] === value)) {
    await api.call('PATCH', '/api/settings', { ...desired, plex_hostname: `https://${connection.ip}` });
    const saved = await api.call('GET', '/api/settings');
    if (!fields.every(([key, value]) => saved?.[key] === value)) throw new SafeError('Plex settings readback failed');
  }

  const identity = await api.call('GET', '/api/media-server');
  if (identity?.machineId !== desired.plex_machine_id) throw new SafeError('Plex server identity did not match');
  const libraries = await api.call('GET', '/api/media-server/libraries');
  if (!Array.isArray(libraries) || !libraries.length) throw new SafeError('No Plex movie or show libraries were returned');
  return libraries.length;
}

export async function backup(config = '/opt/data', destination = '/backup', {
  prune = true,
  Database = createRequire('/opt/app/apps/server/package.json')('better-sqlite3'),
} = {}) {
  process.umask(0o077);
  await mkdir(destination, { recursive: true });
  // The upstream download endpoint streams a live SQLite file; use the online
  // backup API instead so committed WAL content is included atomically.
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
  const final = path.join(destination, stamp + '.sqlite');
  const partial = final + '.partial';
  if (!prune) {
    // The exclusive batch component serializes the two jobs on the data node.
    for (const filename of [final, partial]) {
      const existing = await lstat(filename).catch(error => {
        if (error.code !== 'ENOENT') throw error;
      });
      if (existing) throw new SafeError('Maintainerr initial backup archive already exists');
    }
  }
  const source = new Database(path.join(config, 'maintainerr.sqlite'), { readonly: true, fileMustExist: true });
  try {
    await source.backup(partial);
  } finally {
    source.close();
  }
  const snapshot = new Database(partial, { readonly: true, fileMustExist: true });
  try {
    if (snapshot.pragma('integrity_check', { simple: true }) !== 'ok') {
      throw new SafeError('Maintainerr backup integrity check failed');
    }
  } finally {
    snapshot.close();
  }
  await chmod(partial, 0o600);
  await rename(partial, final);
  if (prune) {
    for (const name of await readdir(destination)) {
      if (/^\d{8}T\d{6}Z\.sqlite$/.test(name)) {
        const filename = path.join(destination, name);
        if ((await stat(filename)).mtimeMs < Date.now() - 14 * 86400000) await unlink(filename);
      }
    }
  }
  console.log('Maintainerr online SQLite backup verified.');
}

async function main() {
  const command = process.argv[2];
  if (command === 'backup') return backup();
  if (command === 'initial-backup') return backup(undefined, undefined, { prune: false });
  if (command === 'stage-seerr-key') {
    const settings = JSON.parse(await readFile('/seerr/settings.json', 'utf8'));
    const key = settings?.main?.apiKey;
    if (typeof key !== 'string' || !key.trim()) throw new SafeError('Seerr API key is missing');
    const { ip, port, name, useSsl, machineId } = settings.plex ?? {};
    await writeFile(SEERR_KEY, key, { mode: 0o440, flag: 'wx' });
    return writeFile(PLEX_CONNECTION, JSON.stringify({ ip, port, name, useSsl, machineId }), { mode: 0o440, flag: 'wx' });
  }
  if (!['reconcile', 'verify'].includes(command)) throw new SafeError('Usage: reconcile_and_backup.mjs reconcile|verify|backup|initial-backup|stage-seerr-key');
  const api = new Api();
  const result = await (command === 'reconcile' ? reconcile(api) : verify(api));
  if (command === 'reconcile') console.log('Sonarr, Radarr and Seerr connections verified.');
  console.log('Maintainerr preserves all media; no rules or collections created.');
  if (command === 'reconcile' && (!result.mediaServerType || result.mediaServerType === 'plex')) {
    try {
      const connection = JSON.parse(await readFile(PLEX_CONNECTION, 'utf8'));
      const libraryCount = await reconcilePlex(api, connection);
      console.log(`Plex library access verified (${libraryCount} libraries).`);
    } catch (error) {
      if (!(error instanceof SafeError)) throw error;
      console.warn(`Plex reconciliation incomplete: ${error.message}`);
    }
  } else if (result.mediaServerType === 'plex') {
    try {
      const plex = await api.call('GET', '/api/settings/test/plex');
      if (plex?.status === 'OK') return console.log('Plex library access verified.');
    } catch (error) {
      if (!(error instanceof SafeError)) throw error;
    }
    console.warn('Plex is configured, but its library connection failed.');
  } else if (!result.mediaServerType) {
    console.log('Authenticate with Plex in Maintainerr to complete media server setup.');
  }
}

if (import.meta.main) {
  main().catch(error => {
    console.error(error instanceof SafeError ? error.message : 'Maintainerr bootstrap failed; inspect private diagnostics.');
    process.exitCode = 1;
  });
}
