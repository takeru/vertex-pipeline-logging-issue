#!/usr/bin/env python3
"""Launch the pipeline on Vertex AI to reproduce the logging issue.

Usage:
    # Set your project and region
    export PROJECT_ID=your-project-id
    export REGION=asia-northeast1

    # Run
    python run_pipeline.py
"""

import os
import datetime

from google.cloud import aiplatform


def main():
    project_id = os.environ.get("PROJECT_ID")
    region = os.environ.get("REGION", "asia-northeast1")
    pipeline_root = os.environ.get(
        "PIPELINE_ROOT",
        f"gs://{project_id}-pipeline-root/parallel-logging-issue"
    )

    if not project_id:
        raise ValueError("PROJECT_ID environment variable is required")

    print(f"Project: {project_id}")
    print(f"Region: {region}")
    print(f"Pipeline Root: {pipeline_root}")

    # Initialize Vertex AI
    aiplatform.init(project=project_id, location=region)

    # Create timestamp for unique job name
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    job_id = f"parallel-logging-issue-repro-{timestamp}"

    print(f"Job ID: {job_id}")
    print()

    # Submit pipeline
    job = aiplatform.PipelineJob(
        display_name=job_id,
        template_path="pipeline.yaml",
        job_id=job_id,
        pipeline_root=pipeline_root,
        enable_caching=False,
    )

    print("Submitting pipeline...")
    job.submit()

    print()
    print("=" * 60)
    print("Pipeline submitted successfully!")
    print("=" * 60)
    print()
    print(f"Pipeline Console URL:")
    print(f"https://console.cloud.google.com/vertex-ai/pipelines/locations/{region}/runs/{job_id}?project={project_id}")
    print()
    print("To check logs in Cloud Logging:")
    print()
    print("1. Check parallel-task-a logs (these WILL appear):")
    print(f'   gcloud logging read \'resource.type="ml_job" AND textPayload:"PARALLEL TASK A"\' --project={project_id} --limit=50')
    print()
    print("2. Check parallel-task-b logs (these will NOT appear - the bug):")
    print(f'   gcloud logging read \'resource.type="ml_job" AND textPayload:"PARALLEL TASK B"\' --project={project_id} --limit=50')
    print()
    print("3. Compare log counts per job_id:")
    print(f'   gcloud logging read \'resource.type="ml_job"\' --project={project_id} --format=\'value(resource.labels.job_id)\' | sort | uniq -c')


if __name__ == "__main__":
    main()
