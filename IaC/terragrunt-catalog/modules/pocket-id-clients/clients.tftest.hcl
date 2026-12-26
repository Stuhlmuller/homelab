mock_provider "pocketid" {}

run "disabled_client" {
  command = plan
  variables {
    applications = {
      monitoring-users = { name = "Grafana", callback = "https://grafana.stinkyboi.com/login/generic_oauth" }
    }
  }
  assert {
    condition     = pocketid_client.app["monitoring-users"].disabled && !pocketid_client.app["monitoring-users"].is_public && pocketid_client.app["monitoring-users"].pkce_enabled && length(pocketid_user.member) == 0
    error_message = "The default must create a disabled confidential client and no users."
  }
}

run "reject_wildcard" {
  command = plan
  variables {
    applications = {
      monitoring-users = { name = "Grafana", callback = "https://grafana.stinkyboi.com/*" }
    }
  }
  expect_failures = [var.applications]
}
