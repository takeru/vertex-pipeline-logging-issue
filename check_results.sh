#!/bin/bash
# Check log counts for recent pipeline jobs
# Usage: ./check_results.sh [hours_ago]

set -e

HOURS_AGO=${1:-2}
PROJECT_ID=${PROJECT_ID:?PROJECT_ID environment variable is required}
REGION=${REGION:-asia-northeast1}

# Calculate timestamp
if [[ "$OSTYPE" == "darwin"* ]]; then
    SINCE=$(date -v-${HOURS_AGO}H -u '+%Y-%m-%dT%H:%M:%SZ')
else
    SINCE=$(date -u -d "$HOURS_AGO hours ago" '+%Y-%m-%dT%H:%M:%SZ')
fi

echo "=== Checking logs since $SINCE ==="
echo ""

# Get all pipelines
PIPELINES=$(gcloud ai custom-jobs list \
    --project="$PROJECT_ID" \
    --region="$REGION" \
    --filter="createTime>=\"$SINCE\"" \
    --format='value(displayName)' 2>/dev/null \
    | sed 's/caip_pipelines_\([0-9]*\)_.*/\1/' \
    | sort -u)

for pipeline_id in $PIPELINES; do
    echo "=== Pipeline $pipeline_id ==="

    # Get jobs for this pipeline, sorted by create time
    JOBS=$(gcloud ai custom-jobs list \
        --project="$PROJECT_ID" \
        --region="$REGION" \
        --filter="displayName~\"$pipeline_id\"" \
        --format='value(name.basename())' \
        --sort-by=createTime 2>/dev/null)

    task_num=1
    has_missing=false

    for job_id in $JOBS; do
        count=$(gcloud logging read \
            "resource.type=\"ml_job\" AND resource.labels.job_id=\"$job_id\"" \
            --project="$PROJECT_ID" \
            --format='json' 2>/dev/null | jq length)

        # Mark as potentially missing if count is low (only lifecycle logs)
        if [ "$count" -lt 15 ]; then
            echo "  Task $task_num: $count logs  ⚠️  MISSING CONTAINER LOGS"
            has_missing=true
        else
            echo "  Task $task_num: $count logs"
        fi
        task_num=$((task_num + 1))
    done

    if [ "$has_missing" = true ]; then
        echo "  >>> ISSUE DETECTED <<<"
    fi
    echo ""
done

echo "Done. Jobs with <15 logs likely have missing container stdout."
