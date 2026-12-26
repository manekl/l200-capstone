output "service_account_email" {
  description = "Least-privilege service account created for the agent runtime."
  value       = google_service_account.agent_runtime.email
}

output "staging_bucket_url" {
  description = "GCS staging bucket for ADK Agent Engine deployments."
  value       = "gs://${google_storage_bucket.adk_staging.name}"
}

output "artifact_registry_repo" {
  description = "Artifact Registry repository path for container builds."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agent_repo.repository_id}"
}
