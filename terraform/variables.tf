variable "project_id" {
  type        = string
  description = "Google Cloud project ID."
}

variable "location" {
  type        = string
  description = "Region for the agent and the image repository."
  default     = "us-central1"
}

variable "repository_name" {
  type        = string
  description = "Artifact Registry repository that holds the image."
  default     = "agents-repo"
}

variable "image_name" {
  type        = string
  description = "Image name inside the repository."
  default     = "weather-agent"
}

variable "image_tag" {
  type        = string
  description = "Image tag to deploy. scripts/03-build.sh prints it and saves it to .env as IMAGE_TAG."

  validation {
    condition     = length(var.image_tag) > 0 && var.image_tag != "latest"
    error_message = "Use the unique tag from scripts/03-build.sh (IMAGE_TAG in .env), not an empty value or \"latest\"."
  }
}

variable "display_name" {
  type        = string
  description = "Name shown in the console."
  default     = "byoc_weather_agent_tf"
}
