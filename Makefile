.PHONY: install lint test eval run web deploy-cloud-run deploy-agent-engine

install:
	uv sync --extra dev --extra gcp

lint:
	uv run ruff check support_triage_agent tests

test:
	uv run pytest -v

eval:
	uv run adk eval support_triage_agent eval/case_triage.evalset.json --config_file_path=eval/test_config.json

run:
	uv run python -m support_triage_agent.runtime --case CASE-2026-001

web:
	uv run adk web .

deploy-cloud-run:
	gcloud run deploy cloud-support-triage-agent \
		--source . \
		--region "$${GOOGLE_CLOUD_LOCATION:-us-central1}" \
		--project "$${GOOGLE_CLOUD_PROJECT}" \
		--set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=$${GOOGLE_CLOUD_PROJECT},GOOGLE_CLOUD_LOCATION=$${GOOGLE_CLOUD_LOCATION:-us-central1},ENABLE_CLOUD_TRACE=TRUE" \
		--no-allow-unauthenticated

deploy-agent-engine:
	adk deploy agent_engine \
		--project "$${GOOGLE_CLOUD_PROJECT}" \
		--region "$${GOOGLE_CLOUD_LOCATION:-us-central1}" \
		--staging_bucket "gs://$${GOOGLE_CLOUD_PROJECT}-adk-staging" \
		--display_name "Cloud Support Case Triage Agent" \
		support_triage_agent
