variable "applications" {
  description = "One confidential browser client and one membership group per app."
  type = map(object({
    name        = string
    callback    = string
    enabled     = optional(bool, false)
    first_party = optional(bool, false)
  }))
  validation {
    condition = alltrue([
      for key, app in var.applications :
      can(regex("^[a-z][a-z0-9-]+$", key)) &&
      can(regex("^https://[a-z0-9-]+[.]stinkyboi[.]com/[A-Za-z0-9_/-]+$", app.callback)) &&
      !startswith(app.callback, "https://id.stinkyboi.com/")
    ]) && length(distinct([for app in values(var.applications) : app.callback])) == length(var.applications)
    error_message = "Use unique, exact private HTTPS callbacks outside the issuer."
  }
}

variable "users" {
  description = "Only explicitly managed non-admin accounts. Import existing accounts before assigning them."
  type = map(object({
    email        = string
    applications = set(string)
  }))
  default = {}
}

resource "pocketid_group" "app" {
  for_each      = var.applications
  name          = each.key
  friendly_name = each.value.name
}

resource "pocketid_client" "app" {
  for_each            = var.applications
  name                = each.value.name
  callback_urls       = [each.value.callback]
  allowed_user_groups = [pocketid_group.app[each.key].id]
  is_public           = false
  pkce_enabled        = true
  disabled            = !each.value.enabled
  skip_consent        = each.value.first_party
  device_code_enabled = false
}

resource "pocketid_user" "member" {
  for_each = var.users
  username = each.key
  email    = each.value.email
  is_admin = false
  groups   = [for app in each.value.applications : pocketid_group.app[app].id]

  lifecycle {
    prevent_destroy = true
  }
}

output "credentials" {
  description = "For encrypted SSM publication by the caller only."
  sensitive   = true
  value = {
    for name, client in pocketid_client.app : name => {
      client_id     = client.client_id
      client_secret = client.client_secret
    }
  }
}
