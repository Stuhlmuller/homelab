mock_provider "google" {
  mock_data "google_organization" {
    defaults = { org_id = "123456789012" }
  }
}

run "gmail_project" {
  command = plan

  variables {
    domain     = "example.org"
    project_id = "example-openclaw-gmail"
  }

  assert {
    condition = (
      google_project.openclaw.org_id == "123456789012" &&
      google_project.openclaw.deletion_policy == "PREVENT" &&
      google_project_service.gmail.project == var.project_id &&
      google_project_service.gmail.service == "gmail.googleapis.com" &&
      !google_project_service.gmail.disable_on_destroy
    )
    error_message = "Keep Gmail enabled on the protected organization project."
  }
}
