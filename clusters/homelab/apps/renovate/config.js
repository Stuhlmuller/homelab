const fs = require('node:fs');
const crypto = require('node:crypto');

const issuerPath = '/var/run/secrets/renovate/issuer-id';
const privateKeyPath = '/var/run/secrets/renovate/private-key';
const ghcrReaderPath = '/var/run/secrets/renovate-harbor-ghcr/config.json';
const quayReaderPath = '/var/run/secrets/renovate-harbor-quay/config.json';
const harborConfigPath = '/var/run/secrets/renovate-harbor/config.json';
const harborHost = 'harbor.stinkyboi.com';
const npmProxy = 'http://nora.nora.svc.cluster.local:4000/npm/';
const gemsProxy = 'http://nora.nora.svc.cluster.local:4000/gems/';
const api = 'https://api.github.com';
const owner = 'Stuhlmuller';

function harborHostRule(path, project, origin, label) {
  let config;
  try {
    config = JSON.parse(fs.readFileSync(path, 'utf8'));
  } catch {
    throw new Error(`Renovate Harbor reader file is unreadable or contains invalid JSON (${label})`);
  }

  const username = `robot$${project}+pull`;
  const auths = config?.auths;
  const reader = auths?.[`${harborHost}/${project}`];
  if (Object.keys(auths ?? {}).length !== 1 || reader?.username !== username ||
      typeof reader.password !== 'string' || !reader.password.trim()) {
    throw new Error(`Renovate Harbor reader file does not match the ${label} proxy contract`);
  }

  return {
    hostType: 'docker',
    // Tag and base /v2/ manifest challenges select a reader by HTTPS origin.
    matchHost: `${origin}/v2/`,
    username,
    password: reader.password,
  };
}

async function githubJson(path, authorization, method = 'GET', body) {
  let response;
  try {
    response = await fetch(`${api}${path}`, {
      method,
      body: JSON.stringify(body),
      headers: {
        Accept: 'application/vnd.github+json',
        Authorization: `Bearer ${authorization}`,
        'User-Agent': 'homelab-renovate',
        'X-GitHub-Api-Version': '2022-11-28',
      },
    });
  } catch {
    throw new Error(`GitHub App ${method} ${path} failed`);
  }
  if (!response.ok) {
    throw new Error(`GitHub App ${method} ${path} returned HTTP ${response.status}`);
  }
  try {
    return await response.json();
  } catch {
    throw new Error(`GitHub App ${method} ${path} returned invalid JSON`);
  }
}

async function installationToken(scope) {
  let issuer;
  let privateKey;
  try {
    issuer = fs.readFileSync(issuerPath, 'utf8').trim();
    privateKey = fs.readFileSync(privateKeyPath, 'utf8');
  } catch {
    throw new Error('Renovate GitHub App credential files are unreadable');
  }
  if (!issuer || !privateKey.trim()) {
    throw new Error('Renovate GitHub App credential files are empty');
  }

  const now = Math.floor(Date.now() / 1000);
  const header = Buffer.from(JSON.stringify({ alg: 'RS256', typ: 'JWT' })).toString('base64url');
  const payload = Buffer.from(JSON.stringify({ iat: now - 60, exp: now + 540, iss: issuer })).toString('base64url');
  const signingInput = `${header}.${payload}`;
  let signature;
  try {
    signature = crypto.sign('RSA-SHA256', Buffer.from(signingInput), privateKey).toString('base64url');
  } catch {
    throw new Error('Renovate GitHub App private key is invalid');
  }

  const jwt = `${signingInput}.${signature}`;
  const installation = await githubJson(`/orgs/${owner}/installation`, jwt);
  if (
    !Number.isSafeInteger(installation?.id) || installation.id <= 0 ||
    installation.account?.login?.toLowerCase() !== owner.toLowerCase() ||
    installation.repository_selection !== 'all'
  ) {
    throw new Error('Renovate GitHub App installation does not cover the owner');
  }

  const result = await githubJson(`/app/installations/${installation.id}/access_tokens`, jwt, 'POST', scope);
  const expiresAt = Date.parse(result?.expires_at);
  if (
    typeof result?.token !== 'string' || !result.token.startsWith('ghs_') ||
    !Number.isFinite(expiresAt) || expiresAt - Date.now() < 3300 * 1000
  ) {
    throw new Error('Renovate GitHub App installation token is invalid or expires too soon');
  }
  return result.token;
}

function renovatePolicy(token) {
  return {
    platform: 'github',
    token,
    username: 'rstuhlmuller-renovate[bot]',
    gitAuthor: 'rstuhlmuller-renovate[bot] <239054205+rstuhlmuller-renovate[bot]@users.noreply.github.com>',
    globalExtends: [
      'config:best-practices',
      ':automergeAll',
      'replacements:all',
      'schedule:automergeDaily',
      'security:openssf-scorecard',
    ],
    npmrc: `registry=${npmProxy}\n`,
    npmrcMerge: true,
    // Containerbase installs npm outside the repository's .npmrc.
    customEnvVariables: {
      URL_REPLACE_1_FROM: 'https://registry.npmjs.org/',
      URL_REPLACE_1_TO: npmProxy,
    },
    packageRules: [{
      description: 'Replace explicit public npm URLs without redirecting private registries.',
      matchDatasources: ['npm'],
      matchRegistryUrls: ['https://registry.npmjs.org', 'https://registry.npmjs.org/'],
      registryUrls: [npmProxy],
    }, {
      description: 'Use the NORA compact index for default RubyGems lookups.',
      matchDatasources: ['rubygems'],
      defaultRegistryUrls: [gemsProxy],
    }, {
      description: 'Route explicit public RubyGems lookups through NORA.',
      matchDatasources: ['rubygems'],
      matchRegistryUrls: ['https://rubygems.org', 'https://rubygems.org/'],
      registryUrls: [gemsProxy],
    }, {
      description: 'Read stable Ruby interpreter versions from the Git tags used by ruby/setup-ruby.',
      matchRepositories: [`${owner}/personal-website`],
      matchDatasources: ['ruby-version'],
      matchDepNames: ['ruby'],
      overrideDatasource: 'git-tags',
      overridePackageName: 'https://github.com/ruby/ruby-builder.git',
      extractVersion: '^ruby-(?<version>[0-9]+[.][0-9]+[.][0-9]+)$',
      versioning: 'ruby',
    }, {
      description: 'Resolve Dev Container feature metadata via the existing GHCR proxy reader.',
      matchRepositories: [`${owner}/personal-website`],
      matchManagers: ['devcontainer'],
      matchDepTypes: ['feature'],
      matchDatasources: ['docker'],
      matchPackageNames: ['ghcr.io/devcontainers/features/terraform', 'ghcr.io/devcontainers/features/aws-cli'],
      overridePackageName: 'harbor.stinkyboi.com:5443/proxy-ghcr/{{{replace "^ghcr[.]io/" "" depName}}}',
    }],
    platformCommit: 'enabled',
    rebaseWhen: 'conflicted',
    autodiscover: true,
    autodiscoverFilter: [`${owner}/*`],
    forkProcessing: 'enabled',
    onboarding: false,
    requireConfig: 'optional',
    labels: ['dependencies'],
    ignoreDeps: ['bridgecrewio/checkov-action'],
    lockFileMaintenance: { enabled: true },
    vulnerabilityAlerts: { enabled: true, labels: ['security'] },
    baseDir: '/tmp/renovate',
    cacheDir: '/cache/renovate',
    repositoryCache: 'enabled',
    cachePrivatePackages: true,
    dryRun: 'full',
  };
}

async function config() {
  const probe = `/cache/renovate/.storage-probe-${crypto.randomUUID()}`;
  try {
    fs.writeFileSync(probe, Buffer.alloc(4096), { flush: true });
    fs.unlinkSync(probe);
  } catch {
    try { fs.unlinkSync(probe); } catch {}
    throw new Error('Renovate cache volume is unavailable or full');
  }
  const hostRules = [
    { matchHost: npmProxy, allowInternal: true },
    { matchHost: gemsProxy, allowInternal: true },
    // A fresh token connection gets its own internal-host check. Keep reader
    // credentials on /v2/ and match only Harbor's scoped Docker token query.
    { hostType: 'docker', matchHost: `https://${harborHost}/service/token?scope=`, allowInternal: true },
    { hostType: 'docker', matchHost: `https://${harborHost}:5443/service/token?scope=`, allowInternal: true },
    { hostType: 'docker', matchHost: `https://${harborHost}:5445/service/token?scope=`, allowInternal: true },
    harborHostRule(harborConfigPath, 'proxy-dockerhub', `https://${harborHost}`, 'Docker Hub'),
    harborHostRule(ghcrReaderPath, 'proxy-ghcr', `https://${harborHost}:5443`, 'GHCR'),
    harborHostRule(quayReaderPath, 'proxy-quay', `https://${harborHost}:5445`, 'Quay'),
    // Harbor enumerates the upstream Cosign tags again for each page.
    {
      hostType: 'docker',
      matchHost: `https://${harborHost}:5443/v2/proxy-ghcr/sigstore/cosign/cosign/tags/list`,
      timeout: 210000,
    },
  ];
  return {
    ...renovatePolicy(await installationToken()),
    internalHostAccess: 'block',
    hostRules,
  };
}

config.renovatePolicy = renovatePolicy;
config.installationToken = installationToken;
config.harborHostRule = harborHostRule;
module.exports = config;
