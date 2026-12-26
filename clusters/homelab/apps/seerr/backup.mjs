import { mkdir, mkdtemp, readFile, readdir, rename, rm, writeFile } from 'node:fs/promises';
import { DatabaseSync, backup } from 'node:sqlite';
import path from 'node:path';

process.umask(0o077);
const destination = '/backup';
const mounts = (await readFile('/proc/self/mounts', 'utf8')).split('\n')
  .map(line => line.split(' ')).filter(fields => fields[1] === destination);
if (mounts.length !== 1 || mounts[0][2] !== 'nfs4' ||
    !['vers=4.1', 'hard', 'local_lock=none'].every(option => mounts[0][3].split(',').includes(option))) {
  throw new Error('Expected a hard NFSv4.1 backup mount with remote locking');
}
const settingsPath = '/app/config/settings.json';
const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
const partial = await mkdtemp(path.join(destination, '.seerr-'));
try {
  const settings = await readFile(settingsPath);
  try {
    const config = JSON.parse(settings.toString('utf8'));
    if (!config || typeof config !== 'object' || Array.isArray(config)) {
      throw new Error('Expected a settings object');
    }
  } catch {
    throw new Error('Seerr settings are not a valid JSON object');
  }
  // Keep SQLite and its WAL on tmpfs. Only closed, standalone files go to NFS.
  const snapshotPath = '/snapshot/db.sqlite3';
  const source = new DatabaseSync('/app/config/db/db.sqlite3', { readOnly: true });
  try {
    await backup(source, snapshotPath);
  } finally {
    source.close();
  }
  const check = new DatabaseSync(snapshotPath);
  try {
    if (check.prepare('PRAGMA journal_mode=DELETE').get().journal_mode !== 'delete') {
      throw new Error('Seerr snapshot still requires WAL');
    }
    if (check.prepare('PRAGMA integrity_check').get().integrity_check !== 'ok') {
      throw new Error('Seerr SQLite snapshot failed its integrity check');
    }
    if (check.prepare('PRAGMA foreign_key_check').get()) {
      throw new Error('Seerr SQLite snapshot contains broken references');
    }
  } finally {
    check.close();
  }
  await mkdir(path.join(partial, 'db'));
  for (const [name, bytes] of [['settings.json', settings], ['db/db.sqlite3', await readFile(snapshotPath)]]) {
    const target = path.join(partial, name);
    await writeFile(target, bytes, { mode: 0o600, flag: 'wx', flush: true });
    if (!bytes.equals(await readFile(target))) {
      throw new Error('Seerr backup readback failed');
    }
  }
  if (!settings.equals(await readFile(settingsPath))) {
    throw new Error('Seerr settings changed during the snapshot');
  }
  await rename(partial, path.join(destination, timestamp));
} finally {
  await rm(partial, { recursive: true, force: true });
}

const cutoff = new Date(Date.now() - 14 * 86_400_000).toISOString().replace(/[:.]/g, '-');
for (const entry of await readdir(destination, { withFileTypes: true })) {
  if (entry.isDirectory() && /^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d{3}Z$/.test(entry.name) && entry.name < cutoff) {
    await rm(path.join(destination, entry.name), { recursive: true });
  }
}
console.log('Seerr settings and SQLite snapshot verified.');
