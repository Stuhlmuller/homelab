// Credential-free native policy evaluation for harbor-image-inventory.py.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const packageRoot = process.argv[2];
assert.ok(packageRoot && path.isAbsolute(packageRoot), 'Pass the installed Renovate package directory');
const version = (await fs.readFile('clusters/homelab/apps/renovate/cronjob.yaml', 'utf8'))
  .match(/ghcr\.io\/renovatebot\/renovate:([^@\s]+)/)[1];
assert.equal(JSON.parse(await fs.readFile(path.join(packageRoot, 'package.json'), 'utf8')).version, version);
const moduleAt = (file) => import(pathToFileURL(path.join(packageRoot, 'dist', file)).href);
const [{ getConfig }, { mergeChildConfig }, { resolveConfigPresets }, { getManagerConfig },
  { getMatchingFiles }, { extractPackageFile }, { applyPackageRules }, { init, levels }] = await Promise.all([
  moduleAt('config/defaults.js'), moduleAt('config/utils.js'), moduleAt('config/presets/index.js'),
  moduleAt('config/index.js'), moduleAt('workers/repository/extract/file-match.js'),
  moduleAt('modules/manager/index.js'), moduleAt('util/package-rules/index.js'), moduleAt('logger/index.js'),
]);
await init(); levels('stdout', 'error');
const require = createRequire(import.meta.url);
const { parseAllDocuments, isMap, isScalar } = createRequire(path.join(packageRoot, 'package.json'))('yaml');
// This exported pure function does not invoke the credential-loading callback.
const runner = require('../../clusters/homelab/apps/renovate/config.js').renovatePolicy('unused');
const globalPreset = (await resolveConfigPresets({ extends: runner.globalExtends })).config;
const repository = (await resolveConfigPresets(JSON.parse(await fs.readFile('renovate.json', 'utf8')))).config;
export const config = mergeChildConfig(getConfig(), mergeChildConfig(globalPreset, mergeChildConfig(runner, repository)));
const nameOf = (dependency) => dependency.packageName ?? dependency.depName;
const signature = (dependency) => JSON.stringify([nameOf(dependency), dependency.currentValue,
  dependency.currentDigest, dependency.datasource, dependency.skipReason]);
const repositoryOf = (image) => image.split('@')[0].replace(/:[^/]*$/, '');

// A file/repository match cannot identify which slot the manager extracts.
// Change only this scalar in memory and require exactly its existing native
// dependency to change identity. Preserve original YAML syntax/anchors; never
// serialize a parsed document or turn an unextracted alias into an image line.
async function dependencyAt(row, documents, content, manager, file, settings, before) {
  const parts = row.slot?.slice(1).split('/').map((part) => /^\d+$/.test(part) ? Number(part) : part);
  if (!parts || parts.includes('embedded-values')) return null;
  const document = documents[parts[0]];
  if (!document || document.errors.length) return null;
  const value = document.getIn(parts.slice(1), true);
  const repository = repositoryOf(row.image);
  const marker = `${repository}-ownership-proof`;
  const candidates = isMap(value) ? ['image', 'repository', 'newName', 'name', 'value']
    .map((key) => value.get(key, true)) : [value];
  for (const scalar of candidates) {
    if (!isScalar(scalar) || scalar.anchor || typeof scalar.value !== 'string' || !scalar.range) continue;
    let replacement;
    if (scalar.value === row.image) replacement = marker + row.image.slice(repository.length);
    else if (scalar.value === repository || repository.endsWith(`/${scalar.value}`)) replacement = `${scalar.value}-ownership-proof`;
    else continue;
    const changed = content.slice(0, scalar.range[0]) + JSON.stringify(replacement) + content.slice(scalar.range[1]);
    const after = (await extractPackageFile(manager, changed, file, settings))?.deps ?? [];
    if (after.length !== before.length) continue;
    const differences = after.flatMap((dependency, index) => signature(dependency) === signature(before[index]) ? [] : [index]);
    if (differences.length !== 1) continue;
    const index = differences[0];
    if (nameOf(before[index]) === repository && nameOf(after[index]) === marker &&
        before[index].currentValue === after[index].currentValue &&
        before[index].currentDigest === after[index].currentDigest) return before[index];
  }
  return null;
}

export async function evaluateRows(input, policy = config, read = fs.readFile) {
  const files = [...new Set(input.map((row) => row.source))];
  const contents = new Map(await Promise.all(files.map(async (file) => {
    assert.ok(file.startsWith('clusters/') && !file.split('/').includes('..'));
    const content = await read(file, 'utf8');
    return [file, { content, documents: parseAllDocuments(content) }];
  })));
  const eligible = new Map();
  const unproven = new Map();
  for (const manager of ['kubernetes', 'helm-values', 'kustomize']) {
    const settings = getManagerConfig(policy, manager);
    if (settings.enabled === false || (policy.enabledManagers?.length && !policy.enabledManagers.includes(manager))) continue;
    for (const file of getMatchingFiles(settings, files)) {
      const { content, documents } = contents.get(file);
      const extracted = (await extractPackageFile(manager, content, file, settings))?.deps ?? [];
      for (const row of input.filter((item) => item.source === file)) {
        if (!extracted.some((dependency) => nameOf(dependency) === repositoryOf(row.image))) continue;
        const dependency = await dependencyAt(row, documents, content, manager, file, settings, extracted);
        if (!dependency) {
          for (const candidate of extracted.filter((item) => nameOf(item) === repositoryOf(row.image))) {
            const resolved = await applyPackageRules({ ...settings, ...candidate, packageFile: file });
            if (candidate.datasource !== 'docker' || candidate.skipReason || resolved.enabled === false ||
                policy.ignoreDeps?.includes(candidate.depName)) continue;
            const key = JSON.stringify([file, row.slot, row.image]);
            unproven.set(key, [...(unproven.get(key) ?? []), manager]);
          }
        }
        if (!dependency || dependency.datasource !== 'docker') continue;
        const resolved = await applyPackageRules({ ...settings, ...dependency, packageFile: file });
        if (resolved.enabled === false || dependency.skipReason || policy.ignoreDeps?.includes(dependency.depName)) continue;
        const key = JSON.stringify([file, row.slot, row.image]);
        const matches = eligible.get(key) ?? [];
        matches.push({ manager, automerge: typeof resolved.automerge === 'boolean' ? resolved.automerge : null });
        eligible.set(key, matches);
      }
    }
  }
  return { version, mode: policy.dryRun ? 'dry-run' : 'write-enabled',
    unproven: [...unproven].filter(([key]) => !eligible.has(key)).map(([key, managers]) => ({
      source: JSON.parse(key)[0], slot: JSON.parse(key)[1], image: JSON.parse(key)[2],
      managers: [...new Set(managers)].sort(), reason: 'file-repository-match-without-slot-proof',
    })),
    dependencies: [...eligible].map(([key, matches]) => ({ source: JSON.parse(key)[0],
      slot: JSON.parse(key)[1], image: JSON.parse(key)[2], repository: repositoryOf(JSON.parse(key)[2]),
      managers: [...new Set(matches.map((match) => match.manager))].sort(),
      automerge: matches.every((match) => match.automerge === true) ? true :
        matches.every((match) => match.automerge === false) ? false : null })) };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  let serialized = '';
  for await (const chunk of process.stdin) serialized += chunk;
  console.log(JSON.stringify(await evaluateRows(JSON.parse(serialized))));
}
