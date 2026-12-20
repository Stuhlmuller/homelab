import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';

export function runnerVersion(spec) {
  const runner = spec.containers.find(({ name }) => name === 'renovate');
  const init = spec.initContainers.find(({ name }) => name === 'prepare-local-cache');
  assert.equal(init.image, runner.image, 'Use the same Renovate build for cache initialization');
  const match = runner.image.match(/^harbor\.stinkyboi\.com\/proxy-ghcr\/renovatebot\/renovate:([^@\s]+)@sha256:[a-f0-9]{64}$/);
  assert.ok(match, 'Expected a pinned Renovate runner from the Harbor GHCR proxy');
  return match[1];
}

export async function verifyRunner(packageRoot) {
  const manifest = path.join(packageRoot, 'package.json');
  const { parse } = createRequire(manifest)('yaml');
  const cron = parse(await fs.readFile('clusters/homelab/apps/renovate/cronjob.yaml', 'utf8'));
  const version = runnerVersion(cron.spec.jobTemplate.spec.template.spec);
  assert.equal(JSON.parse(await fs.readFile(manifest, 'utf8')).version, version, 'Use the declared runner version');
  return version;
}
