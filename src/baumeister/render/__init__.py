"""Driving the renderer: one job out, one process, one result back, one sidecar written.

This is the only package in the engine that knows a subprocess exists. It depends on `views` for
the grammar, the clipping and the arithmetic, and `views` never depends on it, so `query` can ask
what a name means without paying for Node (D11).

This is the import surface. Nothing outside the package reaches into its modules.
"""

from baumeister.render.errors import (
    RendererMissing,
    RenderError,
    RenderFailed,
    SidecarInvalid,
)
from baumeister.render.iteration import RETRIES, RETRY_KINDS, render_again, render_iteration
from baumeister.render.job import (
    AIR_NAME,
    IMAGE_BUDGET_BYTES,
    IMAGE_SIDE,
    JOB_SCHEMA,
    PIXELS_PER_BLOCK_MAX,
    PIXELS_PER_BLOCK_MIN,
    FailureKind,
    ImageBudget,
    Job,
    JobResult,
    JobView,
    RenderFailure,
    UntexturedBlock,
    ViewResult,
    job_view,
)
from baumeister.render.runner import (
    JOB_NAME,
    RENDERER_ENV,
    TIMEOUT_SECONDS,
    render_views,
    renderer_root,
    run_job,
    write_job,
)
from baumeister.render.sidecar import (
    VIEWS_NAME,
    VIEWS_SCHEMA,
    RenderRetry,
    Untextured,
    ViewRecord,
    ViewsSidecar,
    merged,
    read_views_json,
    write_views_json,
)

__all__ = [
    "AIR_NAME",
    "IMAGE_BUDGET_BYTES",
    "IMAGE_SIDE",
    "JOB_NAME",
    "JOB_SCHEMA",
    "PIXELS_PER_BLOCK_MAX",
    "PIXELS_PER_BLOCK_MIN",
    "RENDERER_ENV",
    "RETRIES",
    "RETRY_KINDS",
    "TIMEOUT_SECONDS",
    "VIEWS_NAME",
    "VIEWS_SCHEMA",
    "FailureKind",
    "ImageBudget",
    "Job",
    "JobResult",
    "JobView",
    "RenderError",
    "RenderFailed",
    "RenderFailure",
    "RenderRetry",
    "RendererMissing",
    "SidecarInvalid",
    "Untextured",
    "UntexturedBlock",
    "ViewRecord",
    "ViewResult",
    "ViewsSidecar",
    "job_view",
    "merged",
    "read_views_json",
    "render_again",
    "render_iteration",
    "render_views",
    "renderer_root",
    "run_job",
    "write_job",
    "write_views_json",
]
