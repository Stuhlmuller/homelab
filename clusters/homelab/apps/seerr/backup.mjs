import { chmod, copyFile, mkdir, mkdtemp, readdir, rename, rm } from 'node:fs/promises';
import { DatabaseSync, backup } from 'node:sqlite';
import path from 'node:path';

process.umask(0o077);
const destination = '/backup';
const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
const partial = await mkdtemp(path.join(destination, '.seerr-'));
try {
  const snapshotPath = path.join(partial, 'db', 'db.sqlite3');
  await mkdir(path.dirname(snapshotPath));
  const source = new DatabaseSync('/app/config/db/db.sqlite3', { readOnly: true });
  try {
    await backup(source, snapshotPath);
  } finally {
    source.close();
  }
  const check = new DatabaseSync(snapshotPath, { readOnly: true });
  try {
    if (check.prepare('PRAGMA integrity_check').get().integrity_check !== 'ok') {
      throw new Error('Seerr SQLite snapshot failed its integrity check');
    }
  } finally {
    check.close();
  }
  await chmod(snapshotPath, 0o600);
  await copyFile('/app/config/settings.json', path.join(partial, 'settings.json'));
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
