data "google_organization" "owner" {
  domain = var.domain
}

resource "google_project" "openclaw" {
  name            = "OpenClaw"
  project_id      = var.project_id
  org_id          = data.google_organization.owner.org_id
  deletion_policy = "PREVENT"
}

resource "google_project_service" "gmail" {
  project            = google_project.openclaw.project_id
  service            = "gmail.googleapis.com"
  disable_on_destroy = false
}
