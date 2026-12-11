output "reasoning_engine_resource_name" {
  description = "Full resource name of the deployed agent (projects/.../reasoningEngines/...)."
  value       = google_vertex_ai_reasoning_engine.weather_agent.id
}

output "image_uri" {
  description = "The image the agent runs."
  value       = local.image_uri
}
