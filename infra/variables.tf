variable "project_id" {
  description = "Target Google Cloud project ID for deploying the Support Triage Agent."
  type        = string
}

variable "region" {
  description = "Google Cloud region for Vertex AI, Cloud Run, and staging resources."
  type        = string
  default     = "us-central1"
}
