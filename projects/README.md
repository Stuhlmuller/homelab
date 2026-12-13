# Custom projects

Put new custom application and service code in `projects/<project-name>/`.
Keep each project's source and tests together. Give each project a README
that explains what it does and how to run and test it.

Keep image build recipes in [`builds/`](../builds/), deployment manifests in
[`clusters/homelab/`](../clusters/homelab/), and shared operator commands and
CI helpers in [`scripts/`](../scripts/).

## Projects

- [Codex Cloud signer](codex-cloud-signer/README.md)
- [Deluge metrics](deluge-metrics/README.md) and [Deluge VPN](deluge-vpn/README.md)
- [Harbor vulnerability exporter](harbor-vulnerability-exporter/README.md)
- [Image rewrite webhook](image-rewrite/README.md)
- [Kagent alert adapter](kagent-alert-adapter/README.md) and [PR conflict resolver](kagent-pr-resolver/README.md)
- [LiteLLM gateway](litellm-gateway/README.md)
- [OpenClaw Enterprise reconciler](openclaw-enterprise/README.md)
- [OpenClaw gateway proxy](openclaw-proxy/README.md)
- [OpenWiki viewer](openwiki-viewer/README.md)
