{
  description = "Development shell for operating the homelab";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs =
    { self, nixpkgs, ... }:
    let
      terragruntVersion = "1.2.2";
      # Official release SHA256SUMS verified before pinning these binary hashes.
      terragruntBinaries = {
        aarch64-darwin = {
          target = "darwin_arm64";
          assetId = "735921814";
          hash = "sha256-cGnuxRJ/AHUlsReKeC6AEhg0LPIjYzxuhQh2LeGRZtY=";
        };
        x86_64-darwin = {
          target = "darwin_amd64";
          assetId = "735921509";
          hash = "sha256-vzrEexx3OrZ/Sk52Ho2xaqh6JFThJwjDUHAm3Dv2zfk=";
        };
        aarch64-linux = {
          target = "linux_arm64";
          assetId = "735922884";
          hash = "sha256-pzDH2vL7fdE+bnsBazqJ/U9Ua8gaMfj/GUdIZsVmt1U=";
        };
        x86_64-linux = {
          target = "linux_amd64";
          assetId = "735922533";
          hash = "sha256-G6StEc9qwnfoulmj/c64V2d44i9qJL7dVC6RutnzZJE=";
        };
      };
      xerjVersion = "1.0.0-rc.104";
      xerjArchives = {
        aarch64-darwin = {
          target = "aarch64-apple-darwin";
          assetId = "765590688";
          hash = "sha256-Xxaxfc9Gq7Vm7DOg9HM7RZwPvCKfzQ9YqeataY831Y4=";
        };
        x86_64-darwin = {
          target = "x86_64-apple-darwin";
          assetId = "765590694";
          hash = "sha256-4mQlKPuO9Wj/krAWakoQtQmtJlVo6Ei1datNnvE6LGQ=";
        };
        aarch64-linux = {
          target = "aarch64-unknown-linux-musl";
          assetId = "765530466";
          hash = "sha256-zTrPOzfX+UIVe+uwXvpCIWUbJfB7GKhb7qy1dXZH6k8=";
        };
        x86_64-linux = {
          target = "x86_64-unknown-linux-musl";
          assetId = "765531502";
          hash = "sha256-FijuQBqaEhFWzDgJUPnUiSPm6FZFiuHmZI8O8Y23tpM=";
        };
      };
      systems = [
        "aarch64-darwin"
        "aarch64-linux"
        "x86_64-darwin"
        "x86_64-linux"
      ];

      forEachSystem = nixpkgs.lib.genAttrs systems;
    in
    {
      packages = forEachSystem (
        system:
        let
          pkgs = import nixpkgs { inherit system; };
          archive = xerjArchives.${system};
        in
        {
          openwiki = pkgs.buildNpmPackage {
            pname = "homelab-openwiki";
            version = "0.7.0";
            src = ./builds/openwiki;
            npmDepsHash = "sha256-jz+cp/j9RCcW+v9idCrdvrXOOo5OXiBUSD26Ld1qQuk=";
            dontNpmBuild = true;
            nativeBuildInputs = [
              pkgs.makeWrapper
              pkgs.patch
            ];
            installPhase = ''
              runHook preInstall
              mkdir -p "$out/libexec/openwiki" "$out/bin"
              cp -R node_modules "$out/libexec/openwiki/"
              substituteInPlace "$out/libexec/openwiki/node_modules/openwiki/dist/ingestion/code-mode.js" \
                --replace-fail '    await writeCodeModeAgentSnippets(cwd);' \
                '    if (options.createWorkflow) await writeCodeModeAgentSnippets(cwd);'
              patch -d "$out/libexec/openwiki/node_modules/openwiki" -p1 \
                < ${./builds/openwiki/durable-coverage.patch}
              makeWrapper ${pkgs.nodejs}/bin/node "$out/bin/openwiki" \
                --add-flags "$out/libexec/openwiki/node_modules/openwiki/dist/cli/cli.js"
              runHook postInstall
            '';
            meta.mainProgram = "openwiki";
          };
          terragrunt = pkgs.stdenvNoCC.mkDerivation {
            pname = "terragrunt";
            version = terragruntVersion;
            src = pkgs.fetchurl {
              urls = [
                "https://github.com/gruntwork-io/terragrunt/releases/download/v${terragruntVersion}/terragrunt_${
                  terragruntBinaries.${system}.target
                }"
                "https://api.github.com/repos/gruntwork-io/terragrunt/releases/assets/${
                  terragruntBinaries.${system}.assetId
                }"
              ];
              # The API asset route serves bytes only with this media type.
              curlOptsList = [
                "-H"
                "Accept: application/octet-stream"
              ];
              inherit (terragruntBinaries.${system}) hash;
            };
            dontUnpack = true;
            dontStrip = true;
            installPhase = ''
              runHook preInstall
              install -Dm755 "$src" "$out/bin/terragrunt"
              runHook postInstall
            '';
            meta.mainProgram = "terragrunt";
          };
          xerj = pkgs.stdenvNoCC.mkDerivation {
            pname = "xerj";
            nativeBuildInputs = [ pkgs.makeWrapper ];
            version = xerjVersion;
            src = pkgs.fetchurl {
              urls = [
                "https://github.com/xerj-org/xerj/releases/download/v${xerjVersion}/xerj-${xerjVersion}-${archive.target}.tar.gz"
                "https://api.github.com/repos/xerj-org/xerj/releases/assets/${archive.assetId}"
              ];
              curlOptsList = [
                "-H"
                "Accept: application/octet-stream"
              ];
              inherit (archive) hash;
            };
            dontStrip = true;
            installPhase = ''
              runHook preInstall
              install -Dm755 xerj "$out/libexec/xerj"
              makeWrapper "$out/libexec/xerj" "$out/bin/xerj" --set XERJ_NO_AUTOSTART 1
              runHook postInstall
            '';
            meta.mainProgram = "xerj";
          };
        }
      );

      apps = forEachSystem (
        system:
        let
          pkgs = import nixpkgs { inherit system; };
          validate = pkgs.writeShellApplication {
            name = "validate";
            runtimeInputs = self.devShells.${system}.default.nativeBuildInputs;
            text = ''
              (cd IaC && terragrunt stack generate)
              terragrunt hcl fmt --check
              terragrunt --working-dir IaC/homelab/us-west-2 hcl validate
              actionlint
              nix flake check
            '';
          };
        in
        {
          openwiki = {
            type = "app";
            program = "${self.packages.${system}.openwiki}/bin/openwiki";
            meta.description = "Run the pinned OpenWiki MCP with repository agent-policy preservation";
          };
          validate = {
            type = "app";
            program = "${validate}/bin/validate";
            meta.description = "Run local homelab validation";
          };
        }
      );

      checks = forEachSystem (
        system:
        let
          pkgs = import nixpkgs { inherit system; };
          offlineSource = pkgs.lib.fileset.toSource {
            root = ./.;
            fileset = pkgs.lib.fileset.unions [
              ./scripts
              (pkgs.lib.fileset.fileFilter (file: file.hasExt "py") ./projects)
              ./clusters/homelab/apps/deluge/port-config.py
              (pkgs.lib.fileset.fileFilter (file: file.hasExt "py") ./clusters/homelab/apps/devlake)
              ./IaC/homelab/us-west-2/operator/etcd-backup-storage.hcl
            ];
          };
        in
        {
          kustomize-overlays =
            pkgs.runCommand "homelab-kustomize-overlays"
              {
                nativeBuildInputs = [
                  pkgs.findutils
                  pkgs.kubectl
                ];
              }
              ''
                cd ${
                  pkgs.lib.fileset.toSource {
                    root = ./.;
                    fileset = pkgs.lib.fileset.unions [
                      ./clusters/homelab
                      ./projects
                    ];
                  }
                }
                set -o pipefail
                find clusters/homelab/{apps,platform,argocd} \
                  -mindepth 2 -maxdepth 2 -name kustomization.yaml -printf '%h\0' \
                  | xargs -0 -n 1 -P 4 kubectl kustomize > /dev/null
                touch "$out"
              '';
          openwiki-navigation =
            pkgs.runCommand "homelab-openwiki-navigation" { nativeBuildInputs = [ pkgs.nodejs ]; }
              ''
                cd ${./projects/openwiki-viewer}
                node --test openwiki-viewer-navigation-test.mjs
                touch "$out"
              '';
          openwiki-setup =
            pkgs.runCommand "homelab-openwiki-setup-test"
              {
                nativeBuildInputs = [
                  pkgs.nodejs
                  pkgs.git
                ];
              }
              ''
                node ${./scripts/ci/openwiki-package-test.mjs} ${self.packages.${system}.openwiki}
                mkdir "$out"
                printf 'passed\n' > "$out/result"
              '';
          xerj-cli = pkgs.runCommand "homelab-xerj-cli" { } ''
            ${self.packages.${system}.xerj}/bin/xerj mcp --help | grep -q XERJ_NO_AUTOSTART
            touch "$out"
          '';
          offline-tests =
            pkgs.runCommand "homelab-offline-tests"
              {
                nativeBuildInputs = [
                  pkgs.python3
                  pkgs.git
                ];
                __darwinAllowLocalNetworking = true;
              }
              ''
                cd ${offlineSource}
                python3 -IB -W error::ResourceWarning -m unittest discover -s clusters/homelab/apps/devlake
                for suite in scripts/ci/*etcd*.py projects/*/*test*.py; do
                  python3 -IB -W error::ResourceWarning "$suite"
                done
                mkdir "$out"
                printf 'passed\n' > "$out/result"
              '';
          manifest-policy =
            pkgs.runCommand "homelab-manifest-policy"
              {
                nativeBuildInputs = [ pkgs.conftest ];
              }
              ''
                conftest verify --policy ${./policy}
                conftest test --policy ${./policy} --namespace main ${./.github/workflows}/*.yml
                touch "$out"
              '';
          nix-signature-fixture = pkgs.writeText "homelab-nix-signature-fixture" "cache signature proof\n";
        }
      );

      devShells = forEachSystem (
        system:
        let
          pkgs = import nixpkgs {
            inherit system;
          };
          basePackages = with pkgs; [
            actionlint
            age
            argocd
            awscli2
            bash
            bind.dnsutils
            cloudflared
            conftest
            coreutils
            cosign
            curl
            findutils
            gh
            git
            gnupg
            gitleaks
            gnugrep
            grype
            gnused
            gnutar
            go_1_25
            gzip
            jq
            k9s
            kubernetes-helm
            kind
            kubectl
            kustomize
            lua5_1
            markdownlint-cli
            miniupnpc
            nixVersions.latest
            nodejs
            opentofu
            openssh
            openssl
            perl
            pre-commit
            postgresql_14
            postgresql_18
            prometheus.cli
            python3
            regctl
            ripgrep
            ruff
            ruby
            shellcheck
            shfmt
            skopeo
            sops
            talosctl
            self.packages.${system}.terragrunt
            unzip
            yamllint
            yq-go
          ];
          checkovPackages = pkgs.lib.optionals (system != "x86_64-darwin") [
            # Checkov 3.2.529 misclassifies multi-document YAML and drops
            # component-only builds. Scan the same Helm values as Argo CD.
            (pkgs.checkov.overridePythonAttrs (old: {
              # Terragrunt uses "if" as an attribute as well as a filter.
              dependencies = map (
                dep:
                if dep.pname or "" == "bc-python-hcl2" then
                  dep.overridePythonAttrs (hcl: {
                    postPatch = (hcl.postPatch or "") + ''
                      substituteInPlace hcl2/hcl2.lark \
                        --replace-fail 'identifier : /' '!identifier : "if" | /'
                    '';
                  })
                else
                  dep
              ) old.dependencies;
              patches = (old.patches or [ ]) ++ [ ./builds/checkov/runner.patch ];
            }))
          ];
          # PostgreSQL restore fixtures require a real non-C locale on Linux.
          localePackages = pkgs.lib.optionals pkgs.stdenv.isLinux [ pkgs.glibcLocales ];
        in
        {
          default = pkgs.mkShell {
            packages = basePackages ++ checkovPackages ++ localePackages;
          };
          xerj = pkgs.mkShell {
            packages = basePackages ++ checkovPackages ++ localePackages ++ [ self.packages.${system}.xerj ];
          };
        }
      );
    };
}
