#!/bin/bash
# Run single pipeline 10 times with 5 minute intervals
# Usage: ./run_repeated.sh

set -e

export PROJECT_ID=${PROJECT_ID:?PROJECT_ID environment variable is required}
export REGION=${REGION:-asia-northeast1}
export PIPELINE_ROOT=${PIPELINE_ROOT:?PIPELINE_ROOT environment variable is required}

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-python}"

echo "=== Repeated Single Pipeline Test ==="
echo "Project: $PROJECT_ID"
echo "Region: $REGION"
echo "Runs: 10"
echo "Interval: 5 minutes"
echo ""

JOB_IDS=()

for i in {1..10}; do
    echo "=========================================="
    echo "Run $i/10 - $(date '+%Y-%m-%d %H:%M:%S')"
    echo "=========================================="

    # Run pipeline and capture job ID
    OUTPUT=$($PYTHON "$SCRIPT_DIR/run_pipeline.py" 2>&1)
    JOB_ID=$(echo "$OUTPUT" | grep "Job ID:" | awk '{print $3}')

    echo "Job ID: $JOB_ID"
    JOB_IDS+=("$JOB_ID")

    if [ $i -lt 10 ]; then
        echo "Waiting 5 minutes before next run..."
        sleep 300
    fi
done

echo ""
echo "=========================================="
echo "All runs completed"
echo "=========================================="
echo ""
echo "Job IDs:"
for job_id in "${JOB_IDS[@]}"; do
    echo "  - $job_id"
done

echo ""
echo "To check results, run:"
echo "  ./check_results.sh"
