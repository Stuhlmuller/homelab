mock_provider "pocketid" {}

run "isolated_pilot" {
  command = plan
  variables {
    applications = {
      grafana-pilot = { name = "Grafana pilot", callback = "https://grafana.stinkyboi.com/login/generic_oauth" }
    }
  }
  assert {
    condition     = pocketid_client.app["grafana-pilot"].disabled && !pocketid_client.app["grafana-pilot"].is_public && pocketid_client.app["grafana-pilot"].pkce_enabled && length(pocketid_user.member) == 0
    error_message = "The default must create a disabled confidential client and no users."
  }
}

run "reject_wildcard" {
  command = plan
  variables {
    applications = {
      grafana-pilot = { name = "Grafana", callback = "https://grafana.stinkyboi.com/*" }
    }
  }
  expect_failures = [var.applications]
}
