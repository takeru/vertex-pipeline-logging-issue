"""Minimal reproduction of Vertex AI Pipeline parallel CustomJob logging issue.

Test: No Dataset artifacts, with unbuffered stdout
"""

from kfp import dsl
from kfp.dsl import component


@component(base_image="python:3.11-slim")
def upstream_task() -> str:
    """Upstream task that both parallel tasks depend on."""
    import sys
    import time

    sys.stdout.reconfigure(line_buffering=True)

    print("=" * 50)
    print("UPSTREAM TASK: Starting")
    print("=" * 50)

    for i in range(5):
        print(f"UPSTREAM TASK: Progress {i+1}/5")
        time.sleep(1)

    print("UPSTREAM TASK: Completed")
    return "upstream_output"


@component(base_image="python:3.11-slim")
def parallel_task_a(input_data: str) -> str:
    """First parallel task."""
    import sys
    import time

    sys.stdout.reconfigure(line_buffering=True)

    print("=" * 50)
    print("PARALLEL TASK A: Starting")
    print(f"PARALLEL TASK A: Received input: {input_data}")
    print("=" * 50)

    for i in range(30):
        print(f"PARALLEL TASK A: Processing step {i+1}/30")
        time.sleep(2)

    print("PARALLEL TASK A: Completed successfully")
    return "task_a_output"


@component(base_image="python:3.11-slim")
def parallel_task_b(input_data: str) -> str:
    """Second parallel task."""
    import sys
    import time

    sys.stdout.reconfigure(line_buffering=True)

    print("=" * 50)
    print("PARALLEL TASK B: Starting")
    print(f"PARALLEL TASK B: Received input: {input_data}")
    print("=" * 50)

    for i in range(30):
        print(f"PARALLEL TASK B: Processing step {i+1}/30")
        time.sleep(2)

    print("PARALLEL TASK B: Completed successfully")
    return "task_b_output"


@component(base_image="python:3.11-slim")
def downstream_task_a(input_data: str) -> str:
    """Downstream task after parallel_task_a."""
    print(f"DOWNSTREAM A: Received: {input_data}")
    return "done_a"


@component(base_image="python:3.11-slim")
def downstream_task_b(input_data: str) -> str:
    """Downstream task after parallel_task_b."""
    print(f"DOWNSTREAM B: Received: {input_data}")
    return "done_b"


@dsl.pipeline(
    name="parallel-logging-issue-repro",
    description="Test: No artifacts, unbuffered stdout"
)
def parallel_logging_issue_pipeline():
    upstream = upstream_task()
    upstream.set_caching_options(False)

    task_a = parallel_task_a(input_data=upstream.output)
    task_a.set_caching_options(False)
    task_a.set_cpu_limit("2")
    task_a.set_memory_limit("4Gi")

    task_b = parallel_task_b(input_data=upstream.output)
    task_b.set_caching_options(False)
    task_b.set_cpu_limit("2")
    task_b.set_memory_limit("4Gi")

    down_a = downstream_task_a(input_data=task_a.output)
    down_a.set_caching_options(False)

    down_b = downstream_task_b(input_data=task_b.output)
    down_b.set_caching_options(False)


if __name__ == "__main__":
    from kfp import compiler

    compiler.Compiler().compile(
        pipeline_func=parallel_logging_issue_pipeline,
        package_path="pipeline.yaml"
    )
    print("Pipeline compiled to pipeline.yaml")
