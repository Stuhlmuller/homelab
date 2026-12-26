const { installationToken, harborHostRule, renovatePolicy } = require('./primary.js');

module.exports = async () => {
  const token = await installationToken({ repositories: ['homelab'] });
  const { platform, username, gitAuthor, platformCommit } = renovatePolicy(token);
  const origin = 'https://harbor.stinkyboi.com';
  return {
    platform, username, gitAuthor, platformCommit, token,
    repositories: ['Stuhlmuller/homelab'],
    autodiscover: false,
    onboarding: false,
    // This writer must never inherit general repository updates.
    requireConfig: 'ignored',
    ...require('./dhi.json'),
    internalHostAccess: 'block',
    hostRules: [
      { hostType: 'docker', matchHost: origin + '/service/token?scope=', allowInternal: true },
      harborHostRule('/var/run/secrets/renovate-harbor/config.json', 'homelab', origin, 'DHI'),
    ],
  };
};
