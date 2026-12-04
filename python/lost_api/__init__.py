"""Python API for the LOST star tracker: image generation and the star-tracking pipeline.

Three layers, each a module. Call functions through the module name (``tasks.solve``,
``pipeline.LostRunner``, ``raw.run``) and the layer is visible in your code. Objects pass between
them::

    from lost_api import tasks      # 3. answers: simulate, solve, evaluate; nothing to configure
    from lost_api import pipeline   # 2. every LOST stage and option, typed (LostRunner, *Config)
    from lost_api import raw        # 1. any lost command line, text in and text out

The top level (``from lost_api import LostRunner``) is the pipeline layer, as in earlier versions.
See README.md for the full guide.
"""

from .binary import LostBinary
from .checks import AttitudeCheck, PredictedStar, check_attitude
from .config import (
    ATTITUDE_ALGORITHMS,
    CENTROID_ALGORITHMS,
    STAR_ID_ALGORITHMS,
    TETRA_PAIRINGS,
    AttitudeConfig,
    Camera,
    CentroidConfig,
    ComparisonConfig,
    DatabaseConfig,
    GenerationConfig,
    StarIdConfig,
)
from .errors import (
    LostBinaryNotFoundError,
    LostBuildError,
    LostConfigError,
    LostError,
    LostExecutionError,
    LostTimeoutError,
    LostUnsupportedOptionError,
)
from .images import GrayImage, read_png, write_png
from .results import (
    Attitude,
    AttitudeComparison,
    BatchResult,
    Centroid,
    CentroidComparison,
    DatabaseResult,
    PipelineResult,
    StarIdComparison,
    TimingStats,
)
from .runner import LostRunner, LostWarning
from . import pipeline, raw, tasks  # noqa: E402  (the three layers)

__version__ = "0.5.0"

__all__ = [
    "ATTITUDE_ALGORITHMS",
    "CENTROID_ALGORITHMS",
    "STAR_ID_ALGORITHMS",
    "TETRA_PAIRINGS",
    "Attitude",
    "AttitudeCheck",
    "AttitudeComparison",
    "AttitudeConfig",
    "BatchResult",
    "Camera",
    "Centroid",
    "CentroidComparison",
    "CentroidConfig",
    "ComparisonConfig",
    "DatabaseConfig",
    "DatabaseResult",
    "GenerationConfig",
    "GrayImage",
    "LostBinary",
    "LostBinaryNotFoundError",
    "LostBuildError",
    "LostConfigError",
    "LostError",
    "LostExecutionError",
    "LostRunner",
    "LostTimeoutError",
    "LostUnsupportedOptionError",
    "LostWarning",
    "PipelineResult",
    "PredictedStar",
    "StarIdComparison",
    "StarIdConfig",
    "TimingStats",
    "check_attitude",
    "pipeline",
    "raw",
    "read_png",
    "tasks",
    "write_png",
]
