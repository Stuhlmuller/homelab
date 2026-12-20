import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdir, mkdtemp, readFile, readdir, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { pathToFileURL } from 'node:url';
import test from 'node:test';

test('Seerr retains recovery points until both snapshot files are valid', async (t) => {
  const root = await mkdtemp(path.join(tmpdir(), 'seerr-backup-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const config = path.join(root, 'config');
  const destination = path.join(root, 'backups');
  const old = '2000-01-01T00-00-00-000Z';
  await mkdir(path.join(config, 'db'), { recursive: true });
  await mkdir(path.join(destination, old), { recursive: true });
  const source = new DatabaseSync(path.join(config, 'db/db.sqlite3'));
  source.exec('CREATE TABLE requests (id INTEGER); INSERT INTO requests VALUES (42)');
  source.close();

  // Redirect only the production mount paths into the disposable fixture.
  const script = await readFile(new URL('../../clusters/homelab/apps/seerr/backup.mjs', import.meta.url), 'utf8');
  const entry = path.join(root, 'backup.mjs');
  await writeFile(entry, script
    .replaceAll("'/backup'", JSON.stringify(destination))
    .replaceAll(/'\/app\/config\/([^']+)'/g, (_, file) => JSON.stringify(path.join(config, file))));

  const settings = path.join(config, 'settings.json');
  await writeFile(settings, '{"private-fixture":');
  const malformed = spawnSync(process.execPath, [entry], { encoding: 'utf8' });
  assert.equal(malformed.status, 1);
  assert.match(malformed.stderr, /Seerr settings are not a valid JSON object/);
  assert.doesNotMatch(malformed.stderr, /private-fixture/);
  assert.deepEqual(await readdir(destination), [old]);

  const initialMask = process.umask();
  try {
    for (const invalid of ['null', '[]']) {
      await writeFile(settings, invalid);
      const entryUrl = pathToFileURL(entry);
      // Give each value a new module instance, including after failed evaluation.
      entryUrl.searchParams.set('fixture', invalid);
      await assert.rejects(import(entryUrl.href), { message: 'Seerr settings are not a valid JSON object' });
      assert.deepEqual(await readdir(destination), [old]);
    }
  } finally {
    process.umask(initialMask);
  }

  const valid = '{"private-fixture":true}\n';
  await writeFile(settings, valid);
  execFileSync(process.execPath, [entry]);
  const archives = await readdir(destination);
  assert.equal(archives.length, 1);
  assert.notEqual(archives[0], old);
  const archive = path.join(destination, archives[0]);
  const archivedSettings = path.join(archive, 'settings.json');
  assert.equal(await readFile(archivedSettings, 'utf8'), valid);
  assert.equal((await stat(archivedSettings)).mode & 0o777, 0o600);
  const restored = new DatabaseSync(path.join(archive, 'db/db.sqlite3'), { readOnly: true });
  try {
    assert.equal(restored.prepare('SELECT id FROM requests').get().id, 42);
  } finally {
    restored.close();
  }
});
