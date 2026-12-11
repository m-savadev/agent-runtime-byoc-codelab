locals {
  # One source of truth: the same file the container uses as its allow-list
  # and that deploy/deploy.py sends. Regenerate it with deploy/gen_class_methods.py.
  class_methods = jsondecode(file("${path.module}/../app/class_methods.json"))
  image_uri     = "${var.location}-docker.pkg.dev/${var.project_id}/${var.repository_name}/${var.image_name}:${var.image_tag}"
}

resource "google_vertex_ai_reasoning_engine" "weather_agent" {
  display_name = var.display_name
  description  = "BYOC weather agent deployed with Terraform"
  region       = var.location

  spec {
    agent_framework = "google-adk" # turns on ADK features in the console
    class_methods   = jsonencode(local.class_methods)

    container_spec {
      image_uri = local.image_uri
    }
  }
}
