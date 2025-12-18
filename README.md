# Vertex AI Pipeline CustomJob Container Logs Randomly Missing from Cloud Logging

## Summary

When running Vertex AI Pipelines, some CustomJob container logs are **randomly and completely missing** from Cloud Logging. The jobs complete successfully, but their stdout/stderr output is never collected.

Only Vertex AI system lifecycle logs appear (e.g., "Job is preparing", "Job is running", "Job completed successfully"), while container `print()` output is entirely absent.

This is **not** specific to parallel tasks - any task in a pipeline can be affected.

## Observed Behavior

### Original Issue

Two parallel tasks (Task A and Task B) both depend on the same upstream task's Dataset artifact output:

| Task | Log Count | Content |
|------|-----------|---------|
| Task A | 5,667 | Full container logs |
| Task B | 9 | **Only lifecycle logs, no container stdout** |

Both tasks completed successfully and produced correct output artifacts. Only Cloud Logging collection failed for Task B.

### Reproduction Test Results

**Test 1: Single pipeline with Dataset artifacts + unbuffered stdout**
- One of the parallel tasks had missing container logs (7 logs vs 88 logs)
- Issue reproduced with single pipeline execution

**Test 2: Single pipeline repeated 10 times (5-minute intervals, no concurrency)**
- 8/10 runs: All logs present
- 2/10 runs: upstream_task missing container logs
- **20% failure rate even with completely isolated execution**

| Run | upstream | parallel_a | parallel_b | down_a | down_b | Status |
|-----|----------|------------|------------|--------|--------|--------|
| 1 | 31 | 67 | 67 | 33 | 33 | OK |
| 2 | 31 | 72 | 73 | 33 | 33 | OK |
| 3 | 31 | 67 | 67 | 33 | 33 | OK |
| 4 | **7** | 74 | 73 | 33 | 33 | **FAIL** |
| 5 | 31 | 67 | 67 | 33 | 33 | OK |
| 6 | 31 | 73 | 73 | 33 | 33 | OK |
| 7 | **7** | 67 | 67 | 33 | 33 | **FAIL** |
| 8 | 31 | 67 | 67 | 33 | 33 | OK |
| 9 | 31 | 72 | 72 | 33 | 33 | OK |
| 10 | 31 | 67 | 67 | 33 | 33 | OK |

Note: In failed runs, upstream_task had only 7 logs (lifecycle only), while parallel tasks had full logs (67-74).

**Test 3: 5 pipelines executed simultaneously**
- 4/5 pipelines: All logs present
- 1/5 pipelines: Multiple tasks missing container logs

| Pipeline | upstream | parallel_a | parallel_b | down_a | down_b |
|----------|----------|------------|------------|--------|--------|
| 1 | 31 | 67 | 67 | 33 | 31 |
| 2 | 31 | 67 | 67 | 31 | 31 |
| 3 | 31 | 67 | 67 | 31 | 31 |
| 4 | 31 | 67 | 67 | 31 | 31 |
| **5** | **7** | 67 | 67 | **5** | **5** |

Pipeline 5's missing logs (7, 5, 5 entries) contain **only lifecycle logs**:
```
Job completed successfully.
Finished tearing down training program.
Tearing down training program.
Job is running.
Job is preparing.
Waiting for training program to start.
Waiting for job to be provisioned.
```

No container stdout (e.g., "UPSTREAM TASK: Starting") was collected.

## Key Findings

1. **Not a partial drop** - Container logs are either fully collected or completely missing
2. **Not throttling** - Missing logs don't show partial data; the log stream was never established
3. **Lifecycle logs always present** - Vertex AI system logs appear even when container logs are missing
4. **Jobs succeed** - Output artifacts are correctly produced despite missing logs
5. **Not parallel-task specific** - Affects any task (upstream, parallel, downstream)
6. **Non-deterministic** - Same pipeline configuration sometimes works, sometimes fails
7. **Not load-related** - Occurs even with isolated single-pipeline execution (20% failure rate with 5-minute intervals)

## Hypothesis

The Vertex AI log collection agent randomly fails to attach to the container's stdout stream:
- Race condition in log stream initialization during container startup
- Log agent not ready when container starts writing to stdout
- Infrastructure-level issue independent of user workload

## Environment

- **KFP Version**: 2.14.6
- **google-cloud-aiplatform**: 1.74.0
- **Region**: asia-northeast1
- **Resource Type**: `ml_job` (Cloud Logging)

## Reproduction Steps

### 1. Setup

```bash
cd vertex-pipeline-parallel-logging-issue

python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

gcloud auth application-default login
```

### 2. Compile Pipeline

```bash
python pipeline.py
# Creates pipeline.yaml
```

### 3. Run Multiple Pipelines Simultaneously

```bash
export PROJECT_ID=your-project-id
export REGION=asia-northeast1
export PIPELINE_ROOT=gs://your-bucket/pipeline-root

# Run 5 pipelines at once to increase reproduction probability
for i in {1..5}; do
    python run_pipeline.py &
    sleep 2
done
wait
```

### 4. Check Results (after ~3 minutes)

```bash
# Find jobs from recent pipelines
gcloud ai custom-jobs list \
    --project=$PROJECT_ID \
    --region=$REGION \
    --filter='createTime>="2025-01-01T00:00:00Z"' \
    --format='table(name.basename(),state,createTime)'

# Check log count for each job
JOB_ID=<job_id_from_above>
gcloud logging read "resource.type=\"ml_job\" AND resource.labels.job_id=\"$JOB_ID\"" \
    --project=$PROJECT_ID \
    --format='json' | jq length

# Jobs with only 5-9 logs are affected (only lifecycle logs)
# Jobs with 30+ logs have full container output
```

## Impact

- Cannot monitor task execution in Cloud Logging
- Debugging failures requires alternative log sources
- Log-based alerts and monitoring are unreliable
- Affects audit trails and compliance logging

## Workaround

Since tasks execute correctly (only log collection fails), implement application-level logging to GCS:

```python
@component
def my_task(output_dataset: Output[Dataset]):
    import os

    log_file = "/tmp/task.log"

    def log(msg):
        print(msg)  # May not reach Cloud Logging
        with open(log_file, "a") as f:
            f.write(f"{msg}\n")

    log("Starting task...")
    # ... task logic ...

    # Upload log to GCS with output
    os.makedirs(output_dataset.path, exist_ok=True)
    shutil.copy(log_file, f"{output_dataset.path}/task.log")
```

## Files

- `pipeline.py` - Minimal reproduction pipeline with parallel tasks
- `run_pipeline.py` - Script to submit pipeline to Vertex AI
- `requirements.txt` - Python dependencies

## Related Links

- [Cloud Logging Quotas](https://cloud.google.com/logging/quotas)
- [Vertex AI Pipelines Documentation](https://cloud.google.com/vertex-ai/docs/pipelines)
