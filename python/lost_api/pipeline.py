"""Layer 2, pipeline: every LOST stage and option, typed, checked and parsed.

One Python field per LOST flag (see COMMANDS.md). You choose the algorithms, databases and
parameters; the runner builds the command, runs it and parses the output::

    from lost_api.pipeline import LostRunner, GenerationConfig, CentroidConfig, StarIdConfig

    with LostRunner() as lost:
        result = lost.run_generated(GenerationConfig(seed=7), centroid=CentroidConfig(),
                                    star_id=StarIdConfig())

These are the same objects ``lost_api`` exports at the top level.
"""

from .binary import LostBinary
from .checks import AttitudeCheck, PredictedStar, check_attitude
from .config import (
    ATTITUDE_ALGORITHMS,
    CENTROID_ALGORITHMS,
    DATABASE_SECTIONS,
    STAR_ID_ALGORITHMS,
    TETRA_PAIRINGS,
    AttitudeConfig,
    Camera,
    CentroidConfig,
    ComparisonConfig,
    DatabaseConfig,
    GenerationConfig,
    StarIdConfig,
    database_problem,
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

__all__ = [
    "ATTITUDE_ALGORITHMS", "CENTROID_ALGORITHMS", "DATABASE_SECTIONS", "STAR_ID_ALGORITHMS",
    "TETRA_PAIRINGS", "Attitude", "AttitudeCheck", "AttitudeComparison", "AttitudeConfig",
    "BatchResult", "Camera", "Centroid", "CentroidComparison", "CentroidConfig",
    "ComparisonConfig", "DatabaseConfig", "DatabaseResult", "GenerationConfig", "GrayImage",
    "LostBinary", "LostBinaryNotFoundError", "LostBuildError", "LostConfigError", "LostError",
    "LostExecutionError", "LostRunner", "LostTimeoutError", "LostUnsupportedOptionError",
    "LostWarning", "PipelineResult", "PredictedStar", "StarIdComparison", "StarIdConfig",
    "TimingStats", "check_attitude", "database_problem", "read_png", "write_png",
]
