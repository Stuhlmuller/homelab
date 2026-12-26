#!/usr/bin/env node
/** Maintainerr 3.33.0 bootstrap. Never creates rules or deletes media. */
import { readFile, mkdir, chmod, readdir, lstat, stat, rename, unlink } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

export const BASE = 'http://maintainerr.media.svc.cluster.local:6246';
export const DO_NOTHING = 4;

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
  return { mediaServerSelected: Boolean(settings.media_server_type) };
}

export async function reconcile(api = new Api(), arr = '/arr') {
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
    await api.call(matches.length ? 'PUT' : 'POST',
      matches.length ? endpoint + '/' + matches[0].id : endpoint, desired);
    const saved = await api.call('GET', endpoint);
    const managed = saved.filter(item => item.serverName === name);
    if (managed.length !== 1 || managed[0].url !== desired.url || managed[0].tagExclusions || managed[0].untagOnUnexclude) {
      throw new SafeError('Arr integration readback failed');
    }
  }
  return verify(api);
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
  if (!['reconcile', 'verify'].includes(command)) throw new SafeError('Usage: reconcile_and_backup.mjs reconcile|verify|backup|initial-backup');
  const result = await (command === 'reconcile' ? reconcile() : verify());
  console.log('Maintainerr preserves all media; no rules or collections created.');
  console.log(result.mediaServerSelected
    ? 'Media server selected; library access must be verified separately.'
    : 'Sonarr/Radarr configured; Plex authentication is still required for library setup.');
}

if (import.meta.main) {
  main().catch(error => {
    console.error(error instanceof SafeError ? error.message : 'Maintainerr bootstrap failed; inspect private diagnostics.');
    process.exitCode = 1;
  });
}
