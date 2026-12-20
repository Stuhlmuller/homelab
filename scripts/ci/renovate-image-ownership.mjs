// Credential-free native policy evaluation for harbor-image-inventory.py.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import os from 'node:os';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { fileURLToPath, pathToFileURL } from 'node:url';

const packageRoot = process.argv[2];
assert.ok(packageRoot && path.isAbsolute(packageRoot), 'Pass the installed Renovate package directory');
const version = (await fs.readFile('clusters/homelab/apps/renovate/cronjob.yaml', 'utf8'))
  .match(/harbor\.stinkyboi\.com\/proxy-ghcr\/renovatebot\/renovate:([^@\s]+)/)[1];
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
const execute = promisify(execFile);

const slotValue = (documents, slot) => {
  const parts = slot.slice(1).split('/');
  const document = documents[Number(parts.shift())];
  if (!document || document.errors.length) return null;
  let value = document.toJS();
  for (const part of parts) value = value?.[part];
  if (typeof value === 'string') return value;
  if (typeof value?.image === 'string') return value.image;
  if (typeof value?.repository === 'string') return value.repository +
    (value.tag ? `:${value.tag}` : '') + (value.digest ? `@${value.digest}` : '');
  return null;
};

// Native updates may write scratch files. Isolate them from the checkout and
// always discard them. A parsed alias is covered only if this actual update
// changes its resolved image, not merely another dependency in the file.
async function aliasDependency(row, documents, content, manager, file, settings, before) {
  if (manager !== 'helm-values' || !/[&*]|<<:/.test(content) || slotValue(documents, row.slot) !== row.image) return null;
  const [{ doAutoReplace }, { GlobalConfig }] = await Promise.all([
    moduleAt('workers/repository/update/branch/auto-replace.js'), moduleAt('config/global.js'),
  ]);
  const localDir = await fs.mkdtemp(path.join(os.tmpdir(), 'renovate-slot-proof-'));
  const previous = { ...GlobalConfig.get() };
  GlobalConfig.set({ localDir, cacheDir: localDir });
  try {
    for (const [depIndex, dependency] of before.entries()) {
      if (nameOf(dependency) !== repositoryOf(row.image) || dependency.skipReason || !dependency.currentValue) continue;
      const newValue = dependency.currentValue === '99.99.98' ? '99.99.97' : '99.99.98';
      let changed;
      try {
        changed = await doAutoReplace({ ...settings, ...dependency, manager, packageFile: file,
          depIndex, newValue, newDigest: dependency.currentDigest }, content, false);
      } catch { continue; }
      const after = parseAllDocuments(changed, { merge: true });
      if (after.some((document) => document.errors.length)) continue;
      const expected = row.image.replace(`:${dependency.currentValue}`, `:${newValue}`);
      if (expected !== row.image && slotValue(after, row.slot) === expected) return dependency;
    }
  } finally {
    GlobalConfig.set(previous);
    await fs.rm(localDir, { recursive: true, force: true });
  }
  return null;
}

// Only direct local resources and tag-only native overrides are established.
// Prove both directions with the actual transformer: changing the bootstrap
// image has no effect, while changing the canonical override changes that slot.
async function overrideProofs(input, contents, dependencies, read) {
  const overrides = [];
  for (const owner of dependencies.filter((row) => row.managers.includes('kustomize'))) {
    const configuration = contents.get(owner.source).documents[0]?.toJS();
    const index = Number(owner.slot.match(/^\/0\/images\/(\d+)$/)?.[1]);
    const image = configuration?.images?.[index];
    if (!image?.newTag || image.digest || image.newName) continue;
    const directory = path.posix.dirname(owner.source);
    const resources = (configuration.resources ?? []).map((file) => path.posix.normalize(path.posix.join(directory, file)));
    const targets = input.filter((row) => resources.includes(row.source) && repositoryOf(row.image) === image.name &&
      /\/(?:containers|initContainers|ephemeralContainers)\/\d+$/.test(row.slot));
    if (!targets.length) continue;
    const scratch = await fs.mkdtemp(path.join(os.tmpdir(), 'kustomize-slot-proof-'));
    try {
      const copied = new Set();
      const copy = async (file) => {
        file = path.posix.normalize(file);
        assert.ok(/^(clusters|projects)\//.test(file) && !file.split('/').includes('..'));
        if (copied.has(file)) return;
        let content;
        try { content = contents.get(file)?.content ?? await read(file, 'utf8'); }
        catch (error) {
          if (error.code !== 'EISDIR') throw error;
          await copy(path.posix.join(file, 'kustomization.yaml')); return;
        }
        copied.add(file);
        await fs.mkdir(path.join(scratch, path.dirname(file)), { recursive: true });
        await fs.writeFile(path.join(scratch, file), content);
        if (!/kustomization\.ya?ml$/i.test(file)) return;
        const config = parseAllDocuments(content, { merge: true })[0].toJS();
        // Never read secret generator inputs or fetch remote/Helm resources.
        const supported = new Set(['apiVersion', 'kind', 'namespace', 'components', 'resources',
          'configMapGenerator', 'generatorOptions', 'images']);
        assert.ok(Object.keys(config).every((field) => supported.has(field)));
        const references = [...(config.resources ?? []), ...(config.components ?? []),
          ...(config.configMapGenerator ?? []).flatMap((generator) => generator.files ?? [])];
        for (const reference of references) {
          assert.ok(!reference.includes('://') && !path.posix.isAbsolute(reference));
          await copy(path.posix.join(path.posix.dirname(file), reference.split('=').at(-1)));
        }
      };
      await copy(owner.source);
      const render = async () => parseAllDocuments((await execute('kubectl', ['kustomize', path.join(scratch, directory)],
        { timeout: 30000, maxBuffer: 8 * 1024 * 1024 })).stdout, { merge: true }).map((document) => document.toJS());
      const baseline = await render();
      for (const row of targets) {
        const parts = row.slot.slice(1).split('/');
        let resource = contents.get(row.source).documents[Number(parts.shift())].toJS();
        if (resource?.kind === 'List' && parts[0] === 'items') {
          parts.shift(); resource = resource.items[Number(parts.shift())];
        }
        const resolved = (objects) => {
          const matches = objects.filter((object) => object?.kind === resource.kind && object.metadata?.name === resource.metadata?.name);
          if (matches.length !== 1) return null;
          let value = matches[0];
          for (const part of parts) value = value?.[part];
          return value?.image ?? null;
        };
        const original = resolved(baseline);
        if (original !== `${image.name}:${image.newTag}`) continue;
        const documents = contents.get(row.source).documents.map((document) => document.toJS());
        let target = documents[Number(row.slot.split('/')[1])];
        for (const part of row.slot.split('/').slice(2)) target = target[part];
        const bootstrapProbe = row.image.includes(':98.98.97') ? '98.98.95' : '98.98.97';
        const overrideProbe = original.includes(':98.98.96') ? '98.98.94' : '98.98.96';
        target.image = `${image.name}:${bootstrapProbe}`;
        await fs.writeFile(path.join(scratch, row.source), documents.map((document) => JSON.stringify(document)).join('\n---\n'));
        const bootstrapChanged = resolved(await render());
        await fs.writeFile(path.join(scratch, row.source), contents.get(row.source).content);
        const changed = structuredClone(configuration);
        changed.images[index].newTag = overrideProbe;
        await fs.writeFile(path.join(scratch, owner.source), JSON.stringify(changed));
        const overrideChanged = resolved(await render());
        await fs.writeFile(path.join(scratch, owner.source), contents.get(owner.source).content);
        if (bootstrapChanged === original && overrideChanged !== original &&
            overrideChanged === `${image.name}:${overrideProbe}`) {
          overrides.push({ source: row.source, slot: row.slot, image: row.image,
            effective_image: original, owner_source: owner.source, owner_slot: owner.slot,
            owner_image: owner.image, proof: 'native-kustomize-render-roundtrip' });
        }
      }
    } catch {
      // Unsupported graphs or unavailable native tools remain unestablished.
    } finally { await fs.rm(scratch, { recursive: true, force: true }); }
  }
  return overrides;
}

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
    return [file, { content, documents: parseAllDocuments(content, { merge: true }) }];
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
        const literal = await dependencyAt(row, documents, content, manager, file, settings, extracted);
        const dependency = literal ?? await aliasDependency(row, documents, content, manager, file, settings, extracted);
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
        matches.push({ manager, proof: literal ? 'native-scalar-identity' : 'native-alias-update-roundtrip',
          automerge: typeof resolved.automerge === 'boolean' ? resolved.automerge : null });
        eligible.set(key, matches);
      }
    }
  }
  const dependencies = [...eligible].map(([key, matches]) => ({ source: JSON.parse(key)[0],
    slot: JSON.parse(key)[1], image: JSON.parse(key)[2], repository: repositoryOf(JSON.parse(key)[2]),
    managers: [...new Set(matches.map((match) => match.manager))].sort(),
    proofs: [...new Set(matches.map((match) => match.proof))].sort(),
    automerge: matches.every((match) => match.automerge === true) ? true :
      matches.every((match) => match.automerge === false) ? false : null }));
  return { version, mode: policy.dryRun ? 'dry-run' : 'write-enabled',
    overrides: await overrideProofs(input, contents, dependencies, read),
    unproven: [...unproven].filter(([key]) => !eligible.has(key)).map(([key, managers]) => ({
      source: JSON.parse(key)[0], slot: JSON.parse(key)[1], image: JSON.parse(key)[2],
      managers: [...new Set(managers)].sort(), reason: 'file-repository-match-without-slot-proof',
    })),
    dependencies };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  let serialized = '';
  for await (const chunk of process.stdin) serialized += chunk;
  console.log(JSON.stringify(await evaluateRows(JSON.parse(serialized))));
}
