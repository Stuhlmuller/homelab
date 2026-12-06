inputs = {
  retired_identity = true
  sso_parameters = {
    "/homelab/octelium/entra/client-id"     = { description = "Octelium Microsoft Entra OIDC client ID from the managed application registration." }
    "/homelab/octelium/entra/client-secret" = { description = "Octelium Microsoft Entra OIDC client secret from the managed application password." }
    "/homelab/octelium/entra/issuer-url"    = { description = "Octelium Microsoft Entra OIDC issuer URL." }
    "/homelab/octelium/entra/tenant-id"     = { description = "Octelium Microsoft Entra tenant ID." }
  }
}
