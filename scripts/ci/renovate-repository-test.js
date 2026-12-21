const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const test = require('node:test');

const config = JSON.parse(fs.readFileSync('renovate.json', 'utf8'));
const files = execFileSync('git', ['ls-files', '-z', 'IaC', '.github', 'clusters'], { encoding: 'utf8' }).split('\0');
const matchesFile = (patterns, file) => patterns.some((pattern) => new RegExp(pattern.slice(1, -1)).test(file));

test('only the blocked public npm endpoint is disabled for this repository', () => {
  assert.deepEqual(config.hostRules, [
    { hostType: 'npm', matchHost: 'https://registry.npmjs.org/', enabled: false },
  ]);
});

test('discovers each declared HCL Helm chart once, without matching Git sources', () => {
  let charts = 0;
  for (const file of files.filter((name) => name.endsWith('.hcl'))) {
    const content = fs.readFileSync(file, 'utf8');
    const expected = [...content.matchAll(/^\s*chart\s*=\s*"([^"\s]+)"/gm)].map((match) => match[1]);
    const actual = config.customManagers.filter((manager) => matchesFile(manager.managerFilePatterns, file))
      .flatMap((manager) => manager.matchStrings.flatMap((pattern) => [...content.matchAll(new RegExp(pattern, 'g'))]));
    assert.deepEqual(actual.map((match) => match.groups.chart).sort(), expected.sort(), file);
    for (const match of actual) assert.match(match.groups.currentValue, /^v?\d/);
    charts += expected.length;
  }
  assert.ok(charts > 0, 'chart inventory must not be empty');
  assert.deepEqual(config.argocd.managerFilePatterns,
    ['/^clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application\\.yaml$/']);
  const yamlCharts = files.filter((file) => file.endsWith('.yaml') && /^\s*chart:/m.test(fs.readFileSync(file, 'utf8')));
  assert.deepEqual(yamlCharts, ['clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application.yaml']);
});

test('keeps Nix updates reviewed and preserves image ownership', () => {
  assert.equal(config.nix.enabled, true);
  assert.equal(config.lockFileMaintenance.enabled, true);
  assert.deepEqual(
    config.packageRules.filter((rule) => !rule.overridePackageName)
      .map(({ description: _description, ...rule }) => rule),
    [
      {
        matchManagers: ['kubernetes'],
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage'],
        matchFileNames: ['clusters/homelab/apps/homepage/templates/deployment.yaml'],
        enabled: false,
      },
      {
        matchManagers: ['kubernetes'],
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/library/postgres'],
        matchFileNames: [
          'clusters/homelab/apps/kagent/database-chart/templates/backup.yaml',
          'clusters/homelab/apps/kagent/database-chart/templates/writer.yaml',
        ],
        enabled: false,
      },
      {
        matchManagers: ['kubernetes'],
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey'],
        matchFileNames: ['clusters/homelab/apps/immich/valkey-chart/templates/backup.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/homelab/chainguard/python', 'harbor.stinkyboi.com/homelab/chainguard/curl'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/adguard/adguardhome'],
        matchFileNames: ['clusters/homelab/apps/adguard/deployment.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/library/nginx'],
        matchFileNames: ['clusters/homelab/apps/openwiki/deployment.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/mirror/docker.io/library/busybox'],
        matchFileNames: ['clusters/homelab/apps/image-updater-busybox-canary/deployment.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/homelab/homelab-harbor-core'],
        matchFileNames: ['clusters/homelab/apps/harbor/values.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage'],
        matchFileNames: ['clusters/homelab/apps/homepage/values.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/cloudflare/cloudflared'],
        matchFileNames: ['clusters/homelab/apps/public-tunnel/values.yaml'],
        enabled: false,
      },
      {
        matchDatasources: ['docker'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/policy-bot'],
        matchFileNames: ['clusters/homelab/apps/policy-bot/values.yaml'],
        enabled: false,
      },
      {
        matchManagers: ['nix'],
        groupName: 'Nix toolchain',
        pinDigests: false,
        automerge: false,
      },
      {
        matchManagers: ['custom.regex'],
        matchDatasources: ['docker'],
        matchFileNames: config.customManagers[0].managerFilePatterns,
        pinDigests: false,
      },
      {
        matchManagers: ['kustomize'],
        matchDatasources: ['docker'],
        matchFileNames: ['clusters/homelab/apps/bulldozer-staged/kustomization.yaml'],
        matchPackageNames: ['harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/bulldozer'],
        enabled: false,
      },
      {
        matchManagers: ['kustomize'],
        matchDatasources: ['docker'],
        matchFileNames: ['clusters/homelab/platform/multus-harbor-staged/kustomization.yaml'],
        matchPackageNames: ['harbor.stinkyboi.com/mirror/ghcr.io/k8snetworkplumbingwg/multus-cni'],
        enabled: false,
      },
      {
        matchManagers: ['mise'],
        matchFileNames: ['.github/actions/setup-ci/mise.toml'],
        groupName: 'CI tools',
        separateMajorMinor: false,
      },
    ],
    'preserve automerge outside the exact Image Updater and Nix rules',
  );
});

test('limits Harbor package lookup overrides to the reviewed build and cluster inputs', () => {
  const inputs = [
    ['dockerfile', 'builds/nofx/Dockerfile.backend', 'nofxaios/nofx/nofx-backend'],
    ['dockerfile', 'builds/nofx/Dockerfile.frontend', 'nofxaios/nofx/nofx-frontend'],
    ['kubernetes', 'clusters/homelab/apps/harbor/signing-job.yaml', 'sigstore/cosign/cosign', 'harbor.stinkyboi.com/proxy-ghcr'],
    ['kubernetes', 'clusters/homelab/platform/multus/multus.yaml', 'k8snetworkplumbingwg/multus-cni'],
  ];
  const builds = [
    [['builds/deluge-vpn/Dockerfile', 'builds/openclaw-enterprise/operator.Dockerfile'],
      'docker.io/library/python', 'proxy-dockerhub/library/python'],
    [['builds/harbor-core/Dockerfile'], 'docker.io/goharbor/harbor-core', 'proxy-dockerhub/goharbor/harbor-core'],
    [['builds/nofx/Dockerfile.backend'], 'golang', 'proxy-dockerhub/library/golang'],
    [['builds/nofx/Dockerfile.frontend'], 'node', 'proxy-dockerhub/library/node'],
    [['builds/harbor-core/Dockerfile'], 'cgr.dev/chainguard/go', 'mirror/cgr.dev/chainguard/go'],
    [['builds/openclaw-enterprise/occ.Dockerfile'], 'cgr.dev/chainguard/static', 'mirror/cgr.dev/chainguard/static'],
  ];
  for (const [canonical, port] of [[config.packageRules.at(-2), 5443], [config.packageRules.at(-1), 5445]]) {
    assert.deepEqual(canonical.matchManagers, ['kubernetes', 'helm-values', 'kustomize']);
    assert.deepEqual(canonical.matchDatasources, ['docker']);
    assert.deepEqual(canonical.matchFileNames, ['clusters/homelab/**/*.yaml', 'clusters/homelab/**/*.yml']);
    assert.equal(canonical.matchPackageNames.length, 1);
    assert.equal(canonical.overridePackageName,
      `{{{replace "^harbor[.]stinkyboi[.]com/" "harbor.stinkyboi.com:${port}/" packageName}}}`);
  }
  assert.deepEqual(config.packageRules.slice(0, -2).filter((rule) => rule.overridePackageName)
    .map(({ description: _description, ...rule }) => rule),
  inputs.map(([manager, file, repository, source = 'ghcr.io']) => ({
    matchManagers: [manager],
    matchDatasources: ['docker'],
    matchFileNames: [file],
    matchPackageNames: [`${source}/${repository}`],
    overridePackageName: `harbor.stinkyboi.com:5443/proxy-ghcr/${repository}`,
  })).concat(builds.map(([matchFileNames, source, target]) => ({
    matchManagers: ['dockerfile'],
    matchDatasources: ['docker'],
    matchFileNames,
    matchPackageNames: [source],
    overridePackageName: `harbor.stinkyboi.com/${target}`,
  })), {
    matchManagers: ['kubernetes'],
    matchDatasources: ['docker'],
    matchFileNames: ['clusters/homelab/apps/bulldozer/deployment.yaml'],
    matchPackageNames: ['palantirtechnologies/bulldozer'],
    overridePackageName: 'harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/bulldozer',
  }));
});

test('every SHA-pinned action includes same-line version metadata', () => {
  let actions = 0;
  for (const file of files.filter((name) => name.startsWith('.github/') && /\.ya?ml$/.test(name))) {
    for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
      if (!/^\s*(?:-\s*)?uses: [^ ./]+\/[^ @]+@[a-f0-9]{40}\b/.test(line)) continue;
      assert.match(line, /#\s*v?\d[\w.-]*\s*$/, `${file}: ${line.trim()}`);
      actions += 1;
    }
  }
  assert.ok(actions > 0, 'action inventory must not be empty');
});
