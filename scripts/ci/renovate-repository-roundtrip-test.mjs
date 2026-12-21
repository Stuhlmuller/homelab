import { runnerVersion, verifyRunner } from './renovate-runner-version.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { pathToFileURL } from 'node:url';

const packageRoot = process.argv[2];
assert.ok(packageRoot && path.isAbsolute(packageRoot), 'Pass the installed Renovate package directory');
const declaredVersion = await verifyRunner(packageRoot);
assert.ok(RegExp.escape, 'Use the repository Nix Node.js toolchain');
const moduleAt = (file) => import(pathToFileURL(path.join(packageRoot, 'dist', file)).href);
const [
  { GlobalConfig }, { applyPackageRules }, { extractPackageFile, get: managerProperty },
  { doAutoReplace }, { init: initLogger, levels }, { WORKER_FILE_UPDATE_FAILED },
] = await Promise.all([
  moduleAt('config/global.js'), moduleAt('util/package-rules/index.js'),
  moduleAt('modules/manager/index.js'), moduleAt('workers/repository/update/branch/auto-replace.js'),
  moduleAt('logger/index.js'), moduleAt('constants/error-messages.js'),
]);
await initLogger();
levels('stdout', 'error');
const config = JSON.parse(await fs.readFile('renovate.json', 'utf8'));
const chartManager = config.customManagers[0];
const matchesFile = (patterns, file) => patterns.some((pattern) => new RegExp(pattern.slice(1, -1)).test(file));
const policy = (dependency) => applyPackageRules({ enabled: true, pinDigests: config.pinDigests,
  packageRules: config.packageRules, ...dependency });

async function fixture(run) {
  const localDir = await fs.mkdtemp(path.join(os.tmpdir(), 'renovate-roundtrip-'));
  GlobalConfig.set({ platform: 'github', localDir, cacheDir: localDir });
  try { await run(localDir); } finally {
    GlobalConfig.reset();
    await fs.rm(localDir, { recursive: true, force: true });
  }
}

test('portable runner uses a pinned Harbor build and no initializer', () => {
  const image = 'harbor.stinkyboi.com/proxy-ghcr/renovatebot/renovate:1.2.3@sha256:' + 'a'.repeat(64);
  const spec = (ref, init) => ({
    containers: [{ name: 'renovate', image: ref }],
    initContainers: init ? [{ name: 'prepare-local-cache', image: init }] : [],
  });
  assert.equal(runnerVersion(spec(image)), '1.2.3');
  assert.throws(() => runnerVersion(spec(image, image.replace('1.2.3', '1.2.4'))));
  assert.throws(() => runnerVersion(spec(image.split('@')[0])));
  assert.throws(() => runnerVersion(spec(image.replace('harbor.stinkyboi.com/proxy-ghcr', 'ghcr.io'))));
});

test('a denied npm lookup leaves Harbor discovery available', async () => fixture(async () => {
  const rules = await moduleAt('util/host-rules.js');
  const { Http } = await moduleAt('util/http/index.js');
  const { getDependency } = await moduleAt('modules/datasource/npm/get.js');
  const registry = 'https://registry.npmjs.org';
  const npm = new Http('npm');
  // Exercise the real pre-transport decision without permitting any request.
  let blocked;
  try {
    for (const rule of config.hostRules ?? []) rules.add(rule);
    const result = await getDependency({
      getJson(url) {
        try {
          npm.prepareOptions(new URL(url), {});
        } catch (error) {
          blocked = error.message;
          throw error;
        }
        throw new Error('unexpected transport');
      },
    }, registry, 'fixture');
    assert.equal(blocked, 'host-disabled');
    assert.equal(result, null);
    assert.throws(() => npm.prepareOptions(new URL('/@example%2Ffixture', registry), {}), /host-disabled/);
    assert.notEqual(rules.find({ url: registry + '.example.org/', hostType: 'npm' }).enabled, false);
    for (const port of ['', ':5443', ':5445']) {
      const url = new URL(`https://harbor.stinkyboi.com${port}/v2/`);
      assert.doesNotThrow(() => new Http('docker').prepareOptions(url, {}));
    }
  } finally {
    rules.clear();
  }
}));

test('native Nix keeps the declared channel and reads updated immutable lock data', async () => fixture(async (localDir) => {
  const content = await fs.readFile('flake.nix', 'utf8');
  const lock = JSON.parse(await fs.readFile('flake.lock', 'utf8'));
  await fs.writeFile(path.join(localDir, 'flake.lock'), JSON.stringify(lock));
  const before = await extractPackageFile('nix', content, 'flake.nix', {});
  assert.ok(before.deps.length);
  for (const dependency of before.deps) {
    const resolved = await policy({ ...dependency, manager: 'nix', packageFile: 'flake.nix' });
    assert.equal(resolved.pinDigests, false);
    assert.equal(resolved.enabled, true);
    assert.equal(resolved.automerge, false);
  }
  assert.equal(config.nix.enabled, true);
  assert.equal(config.lockFileMaintenance.enabled, true);
  assert.equal(managerProperty('nix', 'supportsLockFileMaintenance'), true);
  assert.deepEqual(managerProperty('nix', 'lockFileNames'), ['flake.lock']);
  assert.equal(managerProperty('nix', 'lockFileMaintenanceIsDelegatedToPackageManager'), true);

  const dependency = before.deps.find((dep) => dep.depName === 'nixpkgs');
  await assert.rejects(doAutoReplace({ ...dependency, manager: 'nix', packageFile: 'flake.nix',
    depIndex: before.deps.indexOf(dependency), newValue: dependency.currentValue,
    newDigest: '1'.repeat(40), isPinDigest: true }, content, false), { message: WORKER_FILE_UPDATE_FAILED });

  // Model the external Nix command's output; native extraction must retain its
  // immutable revision/hash and tracking channel. No fetch or Nix execution here.
  const original = structuredClone(lock.nodes.nixpkgs.original);
  lock.nodes.nixpkgs.locked.rev = '1'.repeat(40);
  lock.nodes.nixpkgs.locked.narHash = 'sha256-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=';
  await fs.writeFile(path.join(localDir, 'flake.lock'), JSON.stringify(lock));
  const after = await extractPackageFile('nix', content, 'flake.nix', {});
  assert.equal(after.deps.find((dep) => dep.depName === 'nixpkgs').lockedVersion, '1'.repeat(40));
  assert.equal(after.deps.find((dep) => dep.depName === 'nixpkgs').currentValue, dependency.currentValue);
  const readback = JSON.parse(await fs.readFile(path.join(localDir, 'flake.lock'), 'utf8'));
  assert.deepEqual(readback.nodes.nixpkgs.original, original);
  assert.equal(readback.nodes.nixpkgs.locked.narHash, lock.nodes.nixpkgs.locked.narHash);
}));

test('each OCI Helm reference updates and re-extracts with the native manager', async () => fixture(async () => {
  let charts = 0;
  const { execFileSync } = await import('node:child_process');
  const files = execFileSync('git', ['ls-files', '-z', 'IaC'], { encoding: 'utf8' }).split('\0');
  for (const file of files.filter((item) => matchesFile(chartManager.managerFilePatterns, item))) {
    const content = await fs.readFile(file, 'utf8');
    const extracted = await extractPackageFile('regex', content, file, chartManager);
    for (const [depIndex, dependency] of (extracted?.deps ?? []).entries()) {
      if (dependency.datasource !== 'docker') continue;
      charts += 1;
      const resolved = await policy({ ...dependency, manager: 'regex', packageFile: file });
      assert.equal(resolved.pinDigests, false, file);
      assert.equal(resolved.enabled, true, file);
      const upgrade = { ...extracted, ...dependency, manager: 'regex', packageFile: file, depIndex };
      await assert.rejects(doAutoReplace({ ...upgrade, newValue: dependency.currentValue,
        newDigest: `sha256:${'1'.repeat(64)}`, isPinDigest: true }, content, false), { message: WORKER_FILE_UPDATE_FAILED });
      const newValue = dependency.currentValue.startsWith('v') ? 'v99.99.99' : '99.99.99';
      const updated = await doAutoReplace({ ...upgrade, newValue }, content, false);
      assert.notEqual(updated, content, file);
      const after = await extractPackageFile('regex', updated, file, chartManager);
      assert.equal(after.deps[depIndex].currentValue, newValue, file);
      assert.equal(after.deps[depIndex].depName, dependency.depName, file);
      assert.equal(after.deps[depIndex].datasource, 'docker', file);
      assert.equal(updated.replace(newValue, dependency.currentValue), content, file);
    }
  }
  assert.ok(charts > 0);
}));

test('only the Bulldozer base owns the staged image version and digest', async () => fixture(async () => {
  const owner = 'clusters/homelab/apps/bulldozer/deployment.yaml';
  const staged = 'clusters/homelab/apps/bulldozer-staged/kustomization.yaml';
  const content = await fs.readFile(owner, 'utf8');
  const active = await extractPackageFile('kubernetes', content, owner, config.kubernetes);
  const overlay = await extractPackageFile('kustomize', await fs.readFile(staged, 'utf8'), staged, {});
  const images = active.deps.filter((dependency) => dependency.datasource === 'docker');
  assert.equal(images.length, 1);
  assert.equal(overlay.deps.length, 1);
  const [base] = images;
  const [rewrite] = overlay.deps;
  assert.equal(base.depName, 'palantirtechnologies/bulldozer');
  assert.match(base.currentDigest, /^sha256:[0-9a-f]{64}$/);
  assert.equal(rewrite.depName, 'harbor.stinkyboi.com/proxy-dockerhub/' + base.depName);
  const original = await policy({ ...base, manager: 'kubernetes', packageFile: owner });
  assert.equal(original.enabled, true);
  assert.equal(original.pinDigests, true);
  assert.equal(original.packageName, rewrite.depName);
  const other = await policy({ ...base, manager: 'kubernetes', packageFile: 'clusters/other/deployment.yaml' });
  assert.equal(other.packageName, base.packageName);
  const newDigest = 'sha256:' + 'd'.repeat(64);
  const updated = await doAutoReplace({ ...active, ...original, depIndex: active.deps.indexOf(base),
    newValue: base.currentValue, newDigest }, content, false);
  assert.equal(updated, content.replace(base.currentDigest, newDigest));
  const excluded = await policy({ ...rewrite, manager: 'kustomize', packageFile: staged });
  assert.equal(excluded.enabled, false);
  const unrelated = await policy({ ...rewrite, manager: 'kustomize', packageFile: 'clusters/other/kustomization.yaml' });
  assert.equal(unrelated.enabled, true);
}));

test('only the Multus base owns the staged image version and digest', async () => {
  const owner = 'clusters/homelab/platform/multus/multus.yaml';
  const staged = 'clusters/homelab/platform/multus-harbor-staged/kustomization.yaml';
  const active = await extractPackageFile('kubernetes', await fs.readFile(owner, 'utf8'), owner, config.kubernetes);
  const candidate = await extractPackageFile('kustomize', await fs.readFile(staged, 'utf8'), staged, {});
  const images = active.deps.filter((dependency) => dependency.datasource === 'docker' &&
    dependency.depName === 'ghcr.io/k8snetworkplumbingwg/multus-cni');
  assert.equal(images.length, 2);
  const [install, daemon] = images;
  assert.equal(install.depName, daemon.depName);
  assert.equal(install.currentValue, daemon.currentValue);
  assert.equal(install.currentDigest, daemon.currentDigest);
  for (const dependency of images) {
    const resolved = await policy({ ...dependency, manager: 'kubernetes', packageFile: owner });
    assert.equal(resolved.enabled, true);
    assert.equal(resolved.pinDigests, true);
  }
  const [rewrite] = candidate.deps;
  assert.equal(candidate.deps.length, 1);
  assert.equal(rewrite.depName, 'harbor.stinkyboi.com/mirror/' + install.depName);
  const excluded = await policy({ ...rewrite, manager: 'kustomize', packageFile: staged });
  assert.equal(excluded.enabled, false);
  const unrelated = await policy({ ...rewrite, manager: 'kustomize', packageFile: 'clusters/other/kustomization.yaml' });
  assert.equal(unrelated.enabled, true);
});

test('Istio chart updates preserve existing merge policy and version ownership', async () => {
  const packageFile = 'IaC/homelab/us-west-2/apps/istio/stack.hcl';
  const source = await fs.readFile(packageFile, 'utf8');
  const chartFile = await extractPackageFile('regex', source, packageFile, chartManager);
  assert.deepEqual(chartFile.deps.map((dependency) => dependency.depName.split('/').at(-1)),
    ['base', 'istiod', 'cni', 'ztunnel', 'gateway']);
  for (const dependency of chartFile.deps) {
    const input = { ...dependency, manager: 'regex', packageFile, automerge: true };
    const reviewed = await policy(input);
    assert.equal(reviewed.enabled, true);
    assert.equal(reviewed.automerge, input.automerge);
    assert.equal(reviewed.pinDigests, false);
    assert.equal((await policy({ ...input, packageFile: 'IaC/homelab/us-west-2/apps/other/stack.hcl' })).automerge, true);
  }
});

test('skip only incomplete Kubernetes image prefixes in runtime Helm templates', async () => {
  const cases = [
    ['homepage/templates/deployment.yaml', 'proxy-ghcr/gethomepage/homepage'],
    ['immich/valkey-chart/templates/backup.yaml', 'proxy-dockerhub/valkey/valkey'],
    ['kagent/database-chart/templates/backup.yaml', 'proxy-dockerhub/library/postgres'],
    ['kagent/database-chart/templates/writer.yaml', 'proxy-dockerhub/library/postgres'],
  ];
  for (const [file, repository] of cases) {
    const packageFile = `clusters/homelab/apps/${file}`;
    const content = await fs.readFile(packageFile, 'utf8');
    const { deps } = await extractPackageFile('kubernetes', content, packageFile, config.kubernetes);
    const matches = deps.filter((dep) => dep.depName === `harbor.stinkyboi.com/${repository}`);
    assert.equal(matches.length, 1, file);
    const [dep] = matches;
    assert.equal(dep.currentValue, undefined, file);
    assert.equal(dep.currentDigest, undefined, file);
    assert.ok(content.split('\n').some((line) => line.includes(dep.depName) && line.includes('image:') && line.includes('{{')));
    const candidate = { ...dep, manager: 'kubernetes', packageFile };
    assert.equal((await policy(candidate)).enabled, false, file);
    assert.equal((await policy({ ...candidate, packageFile: 'clusters/homelab/apps/example/deployment.yaml' })).enabled, true);
    assert.equal((await policy({ ...candidate, manager: 'helm-values' })).enabled, true);
    assert.equal((await policy({ ...candidate, depName: 'example.org/new', packageName: 'example.org/new' })).enabled, true);
  }
});

test('digest pinning remains enabled for workload images and unrelated managers', async () => {
  for (const dependency of [
    { manager: 'kubernetes', datasource: 'docker', packageFile: 'clusters/homelab/apps/example/deployment.yaml' },
    { manager: 'helm-values', datasource: 'docker', packageFile: 'clusters/homelab/apps/example/values.yaml' },
    { manager: 'github-actions', datasource: 'github-tags', packageFile: '.github/workflows/validate.yml' },
    { manager: 'regex', datasource: 'docker', packageFile: 'builds/example/Dockerfile' },
  ]) {
    const resolved = await policy({ depName: 'example', packageName: 'example', ...dependency });
    assert.equal(resolved.pinDigests, true);
    assert.equal(resolved.enabled, true);
  }
});

test('ownership inventory uses native defaults and preserves exact runtime-owner exclusions', async () => {
  const { execFileSync } = await import('node:child_process');
  const source = 'clusters/homelab/apps/adguard/deployment.yaml';
  const viewer = 'clusters/homelab/apps/openwiki/deployment.yaml';
  const nginx = 'harbor.stinkyboi.com/proxy-dockerhub/library/nginx';
  const excluded = 'clusters/homelab/apps/harbor/values.yaml';
  const images = [...(await fs.readFile(source, 'utf8')).matchAll(/image: (harbor\S+)/g)].map((match) => match[1]);
  const report = JSON.parse(execFileSync(process.execPath,
    ['scripts/ci/renovate-image-ownership.mjs', packageRoot], {
      input: JSON.stringify([
        { source, slot: '/0/spec/template/spec/containers/0', image: images[1] },
        { source: viewer, slot: '/0/spec/template/spec/containers/0', image: nginx + ':latest' },
        { source, slot: '/0/spec/template/spec/initContainers/0', image: images[0] },
        { source: excluded, slot: '/0/core/image', image: 'harbor.stinkyboi.com/homelab/homelab-harbor-core:stable' },
      ]), encoding: 'utf8',
    }));
  assert.equal(report.mode, 'dry-run');
  assert.equal(report.version, declaredVersion);
  assert.ok(!report.dependencies.some((dependency) => dependency.source === viewer && dependency.repository === nginx));
  const dependency = { depName: nginx, packageName: nginx, datasource: 'docker', manager: 'kubernetes' };
  assert.equal((await policy({ ...dependency, packageFile: viewer })).enabled, false);
  assert.equal((await policy({ ...dependency, packageFile: 'clusters/homelab/apps/another/deployment.yaml' })).enabled, true);
  // Exclude the enrolled DNS image without dropping the independent init image.
  assert.ok(!report.dependencies.some((dependency) => dependency.source === source &&
    dependency.repository === 'harbor.stinkyboi.com/proxy-dockerhub/adguard/adguardhome'));
  assert.ok(report.dependencies.some((dependency) => dependency.source === source &&
    dependency.repository === 'harbor.stinkyboi.com/proxy-dockerhub/library/python' &&
    dependency.managers.includes('kubernetes')));
  assert.ok(!report.dependencies.some((dependency) => dependency.source === excluded &&
    dependency.repository === 'harbor.stinkyboi.com/homelab/homelab-harbor-core'));
});

test('native review-only rule and custom slots cannot become automatic ownership', async () => {
  const { evaluateRows, config: inventoryConfig } = await import('./renovate-image-ownership.mjs');
  const { mergeChildConfig } = await moduleAt('config/utils.js');
  const source = 'clusters/homelab/apps/fixture/deployment.yaml';
  const repository = 'harbor.stinkyboi.com/homelab/fixture';
  const image = `${repository}:1.0.0`;
  const content = `apiVersion: v1\nkind: Pod\nmetadata:\n  annotations:\n    source: &shared ${image}\nspec:\n  containers:\n    - name: app\n      image: ${image}\n      env:\n        - name: BUNDLE_IMAGE\n          value: ${image}\n  initContainers:\n    - name: alias\n      image: *shared\nbundle:\n  repository: ${repository}\n  tag: 1.0.0\n`;
  const policy = mergeChildConfig(inventoryConfig, { dryRun: null, packageRules: [{
    matchDatasources: ['docker'], matchPackageNames: [repository], automerge: false,
  }] });
  const rows = ['/0/spec/containers/0', '/0/spec/containers/0/env/0', '/0/bundle', '/0/spec/initContainers/0']
    .map((slot) => ({ source, slot, image }));
  const report = await evaluateRows(rows, policy, async () => content);
  assert.equal(report.mode, 'write-enabled');
  assert.equal(report.dependencies.length, 1);
  assert.equal(report.dependencies[0].slot, rows[0].slot);
  assert.equal(report.dependencies[0].automerge, false);
  assert.deepEqual(report.unproven.map((row) => row.slot).sort(), rows.slice(1).map((row) => row.slot).sort());
  const automatic = await evaluateRows(rows, mergeChildConfig(policy, { packageRules: [{
    matchDatasources: ['docker'], matchPackageNames: [repository], automerge: true,
  }] }), async () => content);
  assert.equal(automatic.dependencies.length, 1);
  assert.equal(automatic.dependencies[0].automerge, true);
  const conflicting = await evaluateRows(rows.map((row) => ({ ...row,
    source: 'clusters/homelab/apps/fixture/values.yaml' })), mergeChildConfig(policy, { packageRules: [
    { matchManagers: ['kubernetes'], automerge: false },
    { matchManagers: ['helm-values'], automerge: true },
  ] }), async () => content);
  assert.deepEqual(conflicting.dependencies[0].managers, ['helm-values', 'kubernetes']);
  assert.equal(conflicting.dependencies[0].automerge, null);
});

test('native Kustomize name-only overrides retain exact source ownership', async () => {
  const { evaluateRows } = await import('./renovate-image-ownership.mjs');
  const { parseSingleYaml } = await moduleAt('util/yaml.js');
  for (const source of ['clusters/homelab/apps/deluge/active-active/kustomization.yaml',
    'clusters/homelab/apps/deluge/active-active/canary/kustomization.yaml']) {
    const image = parseSingleYaml(await fs.readFile(source, 'utf8')).images[0];
    const report = await evaluateRows([{ source, slot: '/0/images/0', image: `${image.name}:${image.newTag}` }]);
    assert.equal(report.dependencies.length, 1, source);
    assert.deepEqual(report.dependencies[0].managers, ['kustomize']);
    assert.equal(report.dependencies[0].repository, image.name);
    assert.equal(report.mode, 'dry-run');
  }
  const source = 'clusters/homelab/apps/fixture/kustomization.yaml';
  const digest = `sha256:${'a'.repeat(64)}`;
  const images = [{ name: 'harbor.stinkyboi.com/homelab/tagged', newTag: 'v1' },
    { name: 'harbor.stinkyboi.com/homelab/pinned', digest },
    { name: 'harbor.stinkyboi.com/homelab/both', newTag: 'v1', digest }];
  const rows = images.map((image, index) => ({ source, slot: `/0/images/${index}`,
    image: image.name + (image.digest ? `@${image.digest}` : `:${image.newTag}`) }));
  const report = await evaluateRows(rows, undefined, async () => JSON.stringify({ kind: 'Kustomization', images }));
  assert.deepEqual(report.dependencies.map((dependency) => dependency.slot), ['/0/images/0', '/0/images/1']);
  // Native Renovate rejects separate newTag+digest; never claim that writer.
  assert.ok(!report.dependencies.some((dependency) => dependency.slot === '/0/images/2'));
});

test('native updates prove each shared Helm image alias without enrolling unrelated fields', async () => {
  const { evaluateRows } = await import('./renovate-image-ownership.mjs');
  const { parseSingleYaml } = await moduleAt('util/yaml.js');
  for (const [source, paths] of [
    ['clusters/homelab/apps/home-assistant/values.yaml', [
      '/controllers/home-assistant/containers/app/image',
      '/controllers/home-assistant/initContainers/prepare-config/image']],
    ['clusters/homelab/apps/deluge/active-active/values.yaml', [
      '/controllers/deluge/containers/vpn-health/image',
      '/controllers/deluge/containers/vpn-metrics/image',
      '/controllers/deluge/initContainers/vpn-guard/image']],
  ]) {
    const parsed = parseSingleYaml(await fs.readFile(source, 'utf8'));
    const rows = paths.map((slot) => {
      let value = parsed;
      for (const part of slot.slice(1).split('/')) value = value[part];
      return { source, slot: `/0${slot}`, image: `${value.repository}:${value.tag}` };
    });
    const report = await evaluateRows(rows);
    assert.deepEqual(report.dependencies.map((row) => row.slot).sort(), rows.map((row) => row.slot).sort());
    assert.ok(report.dependencies.every((row) => row.managers.includes('helm-values')));
    assert.equal(report.mode, 'dry-run');
  }
});

test('actual native Kustomize renders prove canonical overrides for inherited bootstrap images', async () => {
  const { evaluateRows } = await import('./renovate-image-ownership.mjs');
  const repository = 'harbor.stinkyboi.com/homelab/homelab-deluge-vpn';
  const image = `${repository}:staged`;
  for (const [directory, resource, slots] of [
    ['clusters/homelab/apps/deluge/active-active', 'gateways.yaml', [
      '/0/items/0/spec/template/spec/containers/0', '/0/items/1/spec/template/spec/containers/0']],
    ['clusters/homelab/apps/deluge/active-active/canary', 'deployment.yaml', [
      '/0/spec/template/spec/containers/0', '/0/spec/template/spec/containers/1',
      '/0/spec/template/spec/initContainers/0']],
  ]) {
    const rows = slots.map((slot) => ({ source: `${directory}/${resource}`, slot, image }));
    const owner = { source: `${directory}/kustomization.yaml`, slot: '/0/images/0', image };
    const report = await evaluateRows([...rows, owner]);
    assert.equal(report.overrides.length, rows.length, directory);
    assert.ok(report.overrides.every((proof) => proof.owner_source === owner.source &&
      proof.owner_slot === owner.slot && proof.proof === 'native-kustomize-render-roundtrip'));
    // Literal gateway A also has an ineffective bootstrap Renovate writer;
    // inherited gateway B and anchored canary images do not gain a raw writer.
    assert.equal(report.dependencies.filter((row) => row.source === rows[0].source).length,
      resource === 'gateways.yaml' ? 1 : 0);
  }
});

test('an excluded override writer cannot lend ownership to its bootstrap aliases', async () => {
  const { evaluateRows, config: inventoryConfig } = await import('./renovate-image-ownership.mjs');
  const { mergeChildConfig } = await moduleAt('config/utils.js');
  const directory = 'clusters/homelab/apps/deluge/active-active/canary';
  const image = 'harbor.stinkyboi.com/homelab/homelab-deluge-vpn:staged';
  const rows = [
    { source: `${directory}/deployment.yaml`, slot: '/0/spec/template/spec/containers/0', image },
    { source: `${directory}/kustomization.yaml`, slot: '/0/images/0', image },
  ];
  const report = await evaluateRows(rows, mergeChildConfig(inventoryConfig, { packageRules: [{
    matchManagers: ['kustomize'], enabled: false,
  }] }));
  assert.deepEqual(report.overrides, []);
  assert.deepEqual(report.dependencies, []);
});

test('runner routes approved Dev Container features through the existing GHCR reader', async () => fixture(async () => {
  const { default: runner } = await import('../../clusters/homelab/apps/renovate/config.js');
  const { getRegistryRepository } = await moduleAt('modules/datasource/docker/common.js');
  const manager = 'devcontainer';
  const packageFile = '.devcontainer/devcontainer.json';
  const { packageRules } = runner.renovatePolicy('unused');
  for (const feature of ['terraform', 'aws-cli']) {
    const name = `ghcr.io/devcontainers/features/${feature}`;
    const content = JSON.stringify({ features: { [name + ':1']: {} } });
    const extracted = await extractPackageFile(manager, content, packageFile, {});
    const [dep] = extracted.deps;
    const input = { manager, packageFile, ...dep, repository: 'Stuhlmuller/personal-website', packageRules };
    const resolved = await applyPackageRules(input);
    assert.equal(resolved.depName, name);
    assert.equal(resolved.pinDigests, false);
    assert.deepEqual(getRegistryRepository(resolved.packageName, 'https://index.docker.io'), {
      registryHost: 'https://harbor.stinkyboi.com:5443',
      dockerRepository: `proxy-ghcr/devcontainers/features/${feature}`,
    });
    for (const patch of [{ repository: 'Stuhlmuller/renovate' }, { repository: 'other/other' },
      { packageFile: '.devcontainer/other/devcontainer.json' }, { manager: 'dockerfile' }, { depType: 'image' },
      { depName: name + '-other', packageName: name + '-other' }]) {
      const other = await applyPackageRules({ ...input, ...patch });
      assert.equal(other.packageName ?? other.depName, patch.depName ?? name);
    }
    const updated = await doAutoReplace({ ...extracted, ...resolved, depIndex: 0,
      newValue: '2' }, content, false);
    assert.equal(updated, content.replace(name + ':1', name + ':2'));
  }
}));

test('GHCR lookup routes use only the exact Harbor proxy repositories', async () => fixture(async () => {
  const { getRegistryRepository } = await moduleAt('modules/datasource/docker/common.js');
  const packages = [
    ['dockerfile', 'builds/nofx/Dockerfile.backend', 'nofxaios/nofx/nofx-backend', 1],
    ['dockerfile', 'builds/nofx/Dockerfile.frontend', 'nofxaios/nofx/nofx-frontend', 1],
    ['kubernetes', 'clusters/homelab/apps/harbor/signing-job.yaml', 'sigstore/cosign/cosign', 3, 'harbor.stinkyboi.com/proxy-ghcr'],
    ['kubernetes', 'clusters/homelab/platform/multus/multus.yaml', 'k8snetworkplumbingwg/multus-cni', 2],
  ];
  for (const [manager, packageFile, repository, references, source = 'ghcr.io'] of packages) {
    const content = await fs.readFile(packageFile, 'utf8');
    const packageName = `${source}/${repository}`;
    const extracted = await extractPackageFile(manager, content, packageFile, config[manager] ?? {});
    const matches = extracted.deps.filter((dep) => dep.depName === packageName);
    assert.equal(matches.length, references, packageFile);
    for (const dependency of matches) {
      const resolved = await policy({ ...dependency, manager, packageFile });
      assert.equal(resolved.enabled, true, packageFile);
      assert.equal(resolved.depName, packageName);
      assert.equal(resolved.pinDigests, true);
      const destination = getRegistryRepository(resolved.packageName,
        resolved.registryUrls?.[0] ?? 'https://index.docker.io');
      assert.deepEqual(destination, {
        registryHost: 'https://harbor.stinkyboi.com:5443',
        dockerRepository: `proxy-ghcr/${repository}`,
      });
      const unrelated = await policy({ ...dependency, manager, packageFile: 'unrelated/example.yaml' });
      assert.equal(unrelated.packageName ?? unrelated.depName, packageName);

      const newDigest = `sha256:${'1'.repeat(64)}`;
      const depIndex = extracted.deps.indexOf(dependency);
      const updated = await doAutoReplace({ ...extracted, ...resolved, depIndex,
        newValue: dependency.currentValue, newDigest }, content, false);
      assert.notEqual(updated, content, packageFile);
      const after = await extractPackageFile(manager, updated, packageFile, config[manager] ?? {});
      assert.equal(after.deps[depIndex].depName, packageName);
      assert.equal(after.deps[depIndex].currentDigest, newDigest);
    }
  }
}));

test('canonical Harbor GHCR images use the reader port for discovery only', async () => fixture(async () => {
  const { getRegistryRepository } = await moduleAt('modules/datasource/docker/common.js');
  const packageFile = 'clusters/homelab/apps/renovate/cronjob.yaml';
  const content = await fs.readFile(packageFile, 'utf8');
  const extracted = await extractPackageFile('kubernetes', content, packageFile, config.kubernetes);
  const host = 'harbor.stinkyboi.com';
  const repository = 'proxy-ghcr/renovatebot/renovate';
  const name = host + '/' + repository;
  const depIndex = extracted.deps.findIndex((dep) => dep.depName === name);
  assert.ok(depIndex >= 0);
  const input = { manager: 'kubernetes', packageFile, ...extracted.deps[depIndex] };
  const resolved = await policy(input);
  assert.equal(resolved.enabled, true);
  assert.equal(resolved.depName, name);
  assert.deepEqual(getRegistryRepository(resolved.packageName, 'https://index.docker.io'), {
    registryHost: 'https://' + host + ':5443', dockerRepository: repository,
  });
  const newDigest = 'sha256:' + 'b'.repeat(64);
  const updated = await doAutoReplace({ ...extracted, ...resolved, depIndex,
    newValue: input.currentValue, newDigest }, content, false);
  assert.notEqual(updated, content);
  assert.ok(!updated.includes(':5443'));
  const after = await extractPackageFile('kubernetes', updated, packageFile, config.kubernetes);
  assert.equal(after.deps[depIndex].depName, name);
  assert.equal(after.deps[depIndex].currentDigest, newDigest);

  for (const manager of ['kubernetes', 'kustomize', 'helm-values']) {
    const item = { ...input, manager, packageName: name };
    assert.equal((await policy(item)).packageName, host + ':5443/' + repository);
    const quay = '/proxy-quay/jetstack/cert-manager-controller';
    assert.equal((await policy({ ...item, packageName: host + quay })).packageName, host + ':5445' + quay);
    for (const other of [host + '/proxy-ghcr-other/org/img', host + '/proxy-dockerhub/library/nginx',
      host + '/proxy-ghcr/org/../img', host + '/proxy-ghcr/org/{{', 'other.invalid/' + repository,
      host + ':5443/' + repository]) {
      assert.equal((await policy({ ...item, packageName: other })).packageName, other);
    }
    assert.equal((await policy({ ...item, packageFile: 'outside/test.yaml' })).packageName, name);
    assert.equal((await policy({ ...item, datasource: 'npm' })).packageName, name);
  }
  const homepage = host + '/proxy-ghcr/gethomepage/homepage';
  const disabled = await policy({ ...input, depName: homepage, packageName: homepage,
    packageFile: 'clusters/homelab/apps/homepage/templates/deployment.yaml' });
  assert.equal(disabled.enabled, false);
}));

test('Quay Helm lookup keeps the original Harbor repository on write-back', async () => fixture(async () => {
  const { getRegistryRepository } = await moduleAt('modules/datasource/docker/common.js');
  const manager = 'helm-values';
  const packageFile = 'clusters/homelab/apps/argocd-image-updater/values.yaml';
  const content = await fs.readFile(packageFile, 'utf8');
  const extracted = await extractPackageFile(manager, content, packageFile, {});
  const repository = 'proxy-quay/argoprojlabs/argocd-image-updater';
  const name = 'harbor.stinkyboi.com/' + repository;
  const depIndex = extracted.deps.findIndex((dep) => dep.depName === name);
  assert.ok(depIndex >= 0);
  const input = { manager, packageFile, ...extracted.deps[depIndex] };
  const resolved = await policy(input);
  assert.equal(resolved.enabled, true);
  assert.equal(resolved.depName, name);
  assert.deepEqual(getRegistryRepository(resolved.packageName, 'https://index.docker.io'), {
    registryHost: 'https://harbor.stinkyboi.com:5445', dockerRepository: repository,
  });
  const newDigest = 'sha256:' + 'c'.repeat(64);
  const updated = await doAutoReplace({ ...extracted, ...resolved, depIndex,
    newValue: input.currentValue, newDigest }, content, false);
  assert.equal(updated, content.replace(input.currentDigest, newDigest));
}));

test('only setup-ci groups mise updates for the shared tool lock', async () => fixture(async () => {
  const manager = 'mise';
  const packageFile = '.github/actions/setup-ci/mise.toml';
  const content = await fs.readFile(packageFile, 'utf8');
  const extracted = await extractPackageFile(manager, content, packageFile, {});
  assert.ok(extracted.deps.length > 1);
  for (const dependency of extracted.deps) {
    const input = { manager, packageFile, ...dependency };
    const resolved = await policy(input);
    assert.equal(resolved.groupName, 'CI tools');
    assert.equal(resolved.separateMajorMinor, false);
    assert.equal(resolved.enabled, true);
    assert.equal((await policy({ ...input, packageFile: 'other/mise.toml' })).groupName, undefined);
    assert.equal((await policy({ ...input, manager: 'github-actions' })).groupName, undefined);
  }
}));

test('all build base images resolve in Harbor without rewriting their source names', async () => fixture(async () => {
  const { getRegistryRepository } = await moduleAt('modules/datasource/docker/common.js');
  const manager = 'dockerfile';
  let count = 0;
  for await (const packageFile of fs.glob('builds/**/*Dockerfile*')) {
    const content = await fs.readFile(packageFile, 'utf8');
    const extracted = await extractPackageFile(manager, content, packageFile, {});
    for (const [depIndex, dep] of extracted.deps.entries()) {
      if (dep.datasource !== 'docker') continue;
      const input = { ...dep, manager, packageFile };
      const resolved = await policy(input);
      assert.equal(resolved.enabled, true, packageFile);
      assert.equal(resolved.depName, dep.depName);
      assert.equal(resolved.pinDigests, true);
      const route = getRegistryRepository(resolved.packageName, 'https://index.docker.io');
      const source = dep.depName;
      const ghcr = source.startsWith('ghcr.io/');
      const expected = ghcr ? source.replace('ghcr.io/', 'proxy-ghcr/')
        : source.startsWith('cgr.dev/') ? 'mirror/' + source
          : 'proxy-dockerhub/' + (source.includes('/') ? source.replace(/^docker[.]io\//, '') : 'library/' + source);
      assert.equal(route.registryHost, 'https://harbor.stinkyboi.com' + (ghcr ? ':5443' : ''), packageFile);
      assert.equal(route.dockerRepository, expected, packageFile);
      const unrelated = await policy({ ...input, packageFile: 'builds/other/Dockerfile' });
      assert.equal(unrelated.packageName, dep.packageName);
      const newDigest = 'sha256:' + 'd'.repeat(64);
      const updated = await doAutoReplace({ ...extracted, ...resolved, depIndex,
        newValue: dep.currentValue, newDigest }, content, false);
      assert.equal(updated, content.replace(dep.currentDigest, newDigest), packageFile);
      count++;
    }
  }
  assert.equal(count, 9);
}));

test('each enabled native Docker lookup in the tracked tree stays on Harbor', async () => fixture(async () => {
  const { execFileSync } = await import('node:child_process');
  const { config: policyConfig } = await import('./renovate-image-ownership.mjs');
  const { getManagerList } = await moduleAt('modules/manager/index.js');
  const { getManagerConfig } = await moduleAt('config/index.js');
  const { getMatchingFiles } = await moduleAt('workers/repository/extract/file-match.js');
  const { getRegistryRepository } = await moduleAt('modules/datasource/docker/common.js');
  const tracked = execFileSync('git', ['ls-files', '-z'], { encoding: 'utf8' }).split('\0').filter(Boolean);
  const covered = new Set();
  GlobalConfig.set({ platform: 'github', localDir: process.cwd() });
  for (const manager of getManagerList()) {
    if (!managerProperty(manager, 'supportedDatasources')?.includes('docker')) continue;
    if (policyConfig.enabledManagers?.length && !policyConfig.enabledManagers.includes(manager)) continue;
    const settings = getManagerConfig(policyConfig, manager);
    if (settings.enabled === false) continue;
    for (const packageFile of getMatchingFiles(settings, tracked)) {
      assert.ok(managerProperty(manager, 'extractPackageFile'), 'Review aggregate extraction for ' + manager);
      const content = await fs.readFile(packageFile, 'utf8');
      const extracted = await extractPackageFile(manager, content, packageFile, settings);
      for (const dep of extracted?.deps ?? []) {
        if (dep.datasource !== 'docker' || dep.skipReason || policyConfig.ignoreDeps?.includes(dep.depName)) continue;
        const rule = await applyPackageRules({ ...settings, ...dep, packageFile });
        if (rule.enabled === false) continue;
        const lookup = rule.packageName ?? rule.depName;
        for (const registry of rule.registryUrls?.length ? rule.registryUrls : ['https://index.docker.io']) {
          const route = getRegistryRepository(lookup, registry);
          const port = { 'proxy-ghcr': ':5443', 'proxy-quay': ':5445' }[route.dockerRepository.split('/')[0]] ?? '';
          assert.equal(route.registryHost, 'https://harbor.stinkyboi.com' + port,
            [manager, packageFile, dep.depName, route.registryHost].join(' '));
        }
        covered.add(manager);
      }
    }
  }
  for (const manager of ['kubernetes', 'helm-values', 'dockerfile', 'kustomize']) {
    assert.ok(covered.has(manager), 'missing image inventory for ' + manager);
  }
}));
