"""Layer 3, tasks: answers from a camera and an image, with no LOST knowledge needed.

Databases, algorithm parameters and output files are chosen for you, and every answer comes
with a check of whether it can be trusted::

    from lost_api import tasks

    shot = tasks.simulate(read_noise_stddev=0.1, seed=3)   # a synthetic image with its truth
    fix = shot.solve()                                       # or tasks.solve("sky.png", camera)
    print(fix.attitude, fix.trusted, fix.error_deg)
    print(tasks.evaluate(images=30, vary={"read_noise_stddev": [0.05, 0.15]}))

Every object here keeps the pipeline-layer result it was built from in ``.result``, and every
function takes a ``runner=`` (a :class:`~lost_api.LostRunner`) and lower-level configs, so you
can drop down a layer for one step without rewriting the rest.
"""

from __future__ import annotations

import atexit
import hashlib
import itertools
import os
import shutil
import threading
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .checks import AttitudeCheck
from .config import (
    AttitudeConfig,
    Camera,
    CentroidConfig,
    ComparisonConfig,
    DatabaseConfig,
    GenerationConfig,
    StarIdConfig,
)
from .errors import LostConfigError, LostError
from .images import GrayImage, png_size
from .results import Attitude, Centroid, PipelineResult
from .runner import LostRunner, camera_of

#: Star-identification methods by name. LOST's own codes (``py``, ``gv``) work too.
METHODS = {"pyramid": "py", "tetra": "tetra", "geometric-voting": "gv", "py": "py", "gv": "gv"}

_GENERATION_FIELDS = {f.name for f in fields(GenerationConfig)}
_CORRECT_WITHIN_DEG = ComparisonConfig().attitude_threshold_deg

# --------------------------------------------------------------------------------------------
# The shared runner
# --------------------------------------------------------------------------------------------

_default: LostRunner | None = None
_default_lock = threading.Lock()


def default_runner() -> LostRunner:
    """The runner task functions use when not given one. Its files are deleted at exit."""
    global _default
    with _default_lock:
        if _default is None:
            _default = LostRunner()
            atexit.register(_default.close)
        return _default


# --------------------------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Shot:
    """A simulated image together with the truth it was generated from."""

    result: PipelineResult

    @property
    def camera(self) -> Camera:
        return self.result.camera or Camera()

    @property
    def path(self) -> Path | None:
        """The PNG. It lives in the runner's temporary directory: :meth:`save` to keep it."""
        return self.result.image_path

    @property
    def truth(self) -> Attitude | None:
        """The attitude the image was generated at."""
        return self.result.expected_attitude

    @property
    def stars(self) -> tuple[Centroid, ...]:
        """Where each real star landed in the image, with its catalog ID."""
        return self.result.expected_centroids

    def load_image(self) -> Any:
        """The pixels: a numpy array if numpy is installed, else a GrayImage."""
        return self.result.load_image()

    def save(self, path: str | os.PathLike) -> Path:
        """Copy the PNG to ``path`` and return it."""
        if self.path is None:
            raise LostConfigError("This shot has no image (centroids-only generation).")
        target = Path(path).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.path, target)
        return target

    def solve(self, method: str = "pyramid", **options: Any) -> "Solution":
        """:func:`solve` on this shot."""
        return solve(self, method=method, **options)

    def __str__(self) -> str:
        truth = _format_attitude(self.truth) if self.truth else "unknown attitude"
        return f"Shot of {len(self.stars)} stars at {truth}"


@dataclass(frozen=True)
class Solution:
    """An attitude found from an image, and whether it can be trusted.

    ``trusted`` comes from :func:`lost_api.checks.check_attitude`: at least 3 of the 5 brightest
    catalog stars the attitude puts in view were detected. ``error_deg``, ``correct`` and
    ``wrong_ids`` need a simulated image and are ``None`` otherwise.
    """

    result: PipelineResult
    check: AttitudeCheck | None = None

    @property
    def attitude(self) -> Attitude | None:
        return self.result.attitude

    @property
    def found(self) -> bool:
        return self.result.attitude is not None

    @property
    def trusted(self) -> bool | None:
        """``None`` when unchecked (``check=False``), ``False`` when nothing was found."""
        if not self.found:
            return False
        return None if self.check is None else self.check.trusted

    @property
    def stars(self) -> tuple[Centroid, ...]:
        """The detected stars that were identified, with their catalog IDs."""
        return self.result.identified_stars

    @property
    def error_deg(self) -> float | None:
        return self.result.attitude_error_deg

    @property
    def correct(self) -> bool | None:
        """Whether the attitude is within 1 degree of the truth (simulated images only)."""
        if self.error_deg is None:
            return None
        return self.error_deg <= _CORRECT_WITHIN_DEG

    @property
    def wrong_ids(self) -> int | None:
        """How many identified stars were given the wrong catalog ID (simulated images only)."""
        comparison = self.result.star_id_comparison
        return None if comparison is None else comparison.num_incorrect

    def __str__(self) -> str:
        if not self.found:
            return "No attitude found"
        parts = [_format_attitude(self.attitude), f"{len(self.stars)} stars identified"]
        if self.check is not None:
            parts.append(str(self.check))
        if self.error_deg is not None:
            parts.append(f"{self.error_deg:.4f} deg from the truth")
        return ", ".join(parts)


@dataclass(frozen=True)
class EvaluationRow:
    """Outcomes for one method and one combination of the varied settings."""

    method: str
    settings: Mapping[str, Any]
    solutions: tuple[Solution | LostError, ...]

    def _solved(self) -> list[Solution]:
        return [s for s in self.solutions if isinstance(s, Solution)]

    @property
    def images(self) -> int:
        return len(self.solutions)

    @property
    def correct(self) -> int:
        return sum(s.found and bool(s.correct) for s in self._solved())

    @property
    def wrong(self) -> int:
        """Answers more than 1 degree off."""
        return sum(s.found and s.correct is False for s in self._solved())

    @property
    def no_answer(self) -> int:
        return sum(not s.found for s in self._solved())

    @property
    def failed(self) -> int:
        """Images where LOST itself failed."""
        return sum(isinstance(s, LostError) for s in self.solutions)

    @property
    def wrong_but_trusted(self) -> int:
        """Wrong answers the trust check did not catch."""
        return sum(s.found and s.correct is False and bool(s.trusted) for s in self._solved())

    @property
    def correct_but_untrusted(self) -> int:
        """Correct answers the trust check rejected."""
        return sum(s.found and bool(s.correct) and s.trusted is False for s in self._solved())

    @property
    def mean_error_deg(self) -> float | None:
        """Mean attitude error of the correct answers."""
        errors = [s.error_deg for s in self._solved() if s.found and s.correct]
        return sum(errors) / len(errors) if errors else None

    def record(self) -> dict[str, Any]:
        return {"method": self.method, **self.settings, "images": self.images,
                "correct": self.correct, "wrong": self.wrong, "no_answer": self.no_answer,
                "failed": self.failed, "wrong_but_trusted": self.wrong_but_trusted,
                "correct_but_untrusted": self.correct_but_untrusted,
                "mean_error_deg": self.mean_error_deg}


@dataclass(frozen=True)
class Evaluation:
    """Rows from :func:`evaluate`. Print it for a table, or use :meth:`records` for pandas."""

    rows: tuple[EvaluationRow, ...]

    def records(self) -> list[dict[str, Any]]:
        return [row.record() for row in self.rows]

    def __str__(self) -> str:
        records = self.records()
        if not records:
            return "(no rows)"
        columns = list(records[0])
        cells = [[_cell(r[c]) for c in columns] for r in records]
        widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
        lines = ["  ".join(c.ljust(w) for c, w in zip(columns, widths))]
        lines += ["  ".join(v.ljust(w) for v, w in zip(row, widths)) for row in cells]
        return "\n".join(lines)


# --------------------------------------------------------------------------------------------
# Tasks
# --------------------------------------------------------------------------------------------


def simulate(camera: Camera | None = None, attitude: Any = None, *,
             generation: GenerationConfig | None = None, runner: LostRunner | None = None,
             **options: Any) -> Shot:
    """Generate a synthetic star image and its truth.

    ``attitude`` is ``(ra_deg, de_deg)``, ``(ra_deg, de_deg, roll_deg)``, an
    :class:`~lost_api.Attitude`, ``"random"``, or ``None`` for LOST's default (Orion).
    ``options`` are any :class:`~lost_api.GenerationConfig` fields, e.g. ``read_noise_stddev``,
    ``false_stars``, ``seed``, ``x_resolution``; ``generation`` is a whole config to start from.
    """
    config = _generation(generation or GenerationConfig(), options)
    config = _with_attitude(config, attitude)
    result = (runner or default_runner()).generate(config, camera)
    return Shot(result)


def solve(image: Any, camera: Camera | None = None, *, method: str = "pyramid",
          centroid: CentroidConfig | None = None, star_id: StarIdConfig | None = None,
          attitude: AttitudeConfig | None = None, check: bool = True,
          runner: LostRunner | None = None) -> Solution:
    """Find the attitude of ``image`` and check whether it can be trusted.

    ``image`` is a PNG path, a numpy array, a GrayImage, a :class:`Shot`, a :class:`Solution` or a
    :class:`~lost_api.PipelineResult`. Without ``camera`` a shot's or result's own camera is used,
    else LOST's default (20 degree field of view). ``method`` is ``"pyramid"``, ``"tetra"`` or
    ``"geometric-voting"``; the matching database is built for the camera and cached. Pass
    pipeline-layer configs (``centroid``, ``star_id``, ``attitude``) to override any stage.
    """
    lost = runner or default_runner()
    camera = camera_of(image, camera)
    stages = dict(centroid=centroid or CentroidConfig(),
                  star_id=_star_id(method, star_id, camera, _resolution(image)),
                  attitude=attitude or AttitudeConfig())
    generated = _generated(image)
    if generated is not None:
        result = lost.run_generated(generated.generation, camera, **stages)
        if not _same_pixels(result.image_path, generated.image_path):
            result = _with_truth(lost.run_image(generated, camera, **stages), generated)
    else:
        result = lost.run_image(image, camera, **stages)
        source = getattr(image, "result", image)
        if isinstance(source, PipelineResult) and source.expected_attitude is not None:
            result = _with_truth(result, source)
    return Solution(result, lost.check_attitude(result) if check else None)


def evaluate(camera: Camera | None = None, *, methods: str | Iterable[str] = "pyramid",
             images: int = 20, vary: Mapping[str, Sequence[Any]] | None = None,
             generation: GenerationConfig | None = None, first_seed: int = 1,
             workers: int | None = None, runner: LostRunner | None = None,
             **options: Any) -> Evaluation:
    """Solve ``images`` simulated images per method and setting, and count the outcomes.

    Images have random attitudes, ``exposure=1.0`` and seeds ``first_seed``, ``first_seed + 1``,
    ... unless ``generation`` or ``options`` (GenerationConfig fields) say otherwise. (At LOST's
    default exposure of 0.2, most random patches of sky are too dim to solve.) ``vary`` maps
    GenerationConfig fields to the values to try, e.g. ``{"read_noise_stddev": [0, 0.1]}``;
    every combination gets its own row. ``workers`` LOST processes run at once (default: one per
    CPU).
    """
    lost = runner or default_runner()
    camera = camera or Camera()
    base = _generation(generation or GenerationConfig(random_attitudes=True, exposure=1.0),
                       options)
    vary = dict(vary or {})
    unknown = set(vary) - _GENERATION_FIELDS
    if unknown:
        raise LostConfigError(f"vary: not GenerationConfig fields: {sorted(unknown)}")
    if isinstance(methods, str):
        methods = [methods]
    rows = []
    for method in methods:
        for combo in itertools.product(*vary.values()):
            settings = dict(zip(vary, combo))
            config = replace(base, **settings)
            star_id = _star_id(method, None, camera, (config.x_resolution, config.y_resolution))
            configs = [replace(config, seed=first_seed + i) for i in range(images)]
            results = lost.run_generated_many(
                configs, camera, centroid=CentroidConfig(), star_id=star_id,
                attitude=AttitudeConfig(), max_workers=workers, return_exceptions=True)
            solutions = tuple(r if isinstance(r, LostError)
                              else Solution(r, lost.check_attitude(r)) for r in results)
            rows.append(EvaluationRow(method, settings, solutions))
    return Evaluation(tuple(rows))


# --------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------


def _generation(base: GenerationConfig, options: Mapping[str, Any]) -> GenerationConfig:
    unknown = set(options) - _GENERATION_FIELDS
    if unknown:
        raise LostConfigError(f"Not GenerationConfig fields: {sorted(unknown)}. "
                              f"Valid: {', '.join(sorted(_GENERATION_FIELDS))}")
    return replace(base, **options) if options else base


def _with_attitude(config: GenerationConfig, attitude: Any) -> GenerationConfig:
    if attitude is None:
        return config
    if attitude == "random":
        return replace(config, random_attitudes=True)
    if isinstance(attitude, Attitude):
        attitude = (attitude.ra_deg, attitude.de_deg, attitude.roll_deg)
    values = tuple(attitude)
    if len(values) not in (2, 3):
        raise LostConfigError("attitude must be (ra_deg, de_deg[, roll_deg]), an Attitude, "
                              "or 'random'")
    ra, de, *roll = values
    return replace(config, ra_deg=ra, de_deg=de, roll_deg=roll[0] if roll else 0.0,
                   random_attitudes=False)


def _star_id(method: str, star_id: StarIdConfig | None, camera: Camera,
             resolution: tuple[int, int] | None) -> StarIdConfig:
    if star_id is None:
        if method not in METHODS:
            raise LostConfigError(f"Unknown method {method!r}; choose from {sorted(METHODS)}")
        star_id = StarIdConfig(algorithm=METHODS[method])
    if star_id.database is None and resolution is not None:
        star_id = replace(star_id, database=DatabaseConfig.for_camera(camera, resolution,
                                                                      star_id.algorithm))
    return star_id


def _resolution(image: Any) -> tuple[int, int] | None:
    source = getattr(image, "result", image)
    if isinstance(source, PipelineResult):
        return source.resolution
    if isinstance(source, (str, os.PathLike)):
        return png_size(source)
    if isinstance(source, GrayImage):
        return (source.width, source.height)
    shape = getattr(source, "shape", None)
    return (int(shape[1]), int(shape[0])) if shape is not None and len(shape) >= 2 else None


def _generated(image: Any) -> PipelineResult | None:
    """The generated result behind ``image`` if it can be regenerated exactly, else None."""
    source = getattr(image, "result", image)
    if (isinstance(source, PipelineResult) and source.source == "generated"
            and source.generation is not None and source.generation.has_image
            and not source.generation.time_based_seed):
        return source
    return None


def _same_pixels(a: Path | None, b: Path | None) -> bool:
    """True if both PNGs match, or the original is gone so there is nothing to compare."""
    if a is None or b is None:
        return False
    if not b.is_file():
        return True
    return _sha256(a) == _sha256(b)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _with_truth(result: PipelineResult, source: PipelineResult) -> PipelineResult:
    return replace(result, expected_attitude=source.expected_attitude,
                   expected_centroids=source.expected_centroids)


def _format_attitude(attitude: Attitude) -> str:
    return (f"RA {attitude.ra_deg:.3f}, DE {attitude.de_deg:.3f}, "
            f"roll {attitude.roll_deg:.3f} deg")


def _cell(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


__all__ = ["METHODS", "Evaluation", "EvaluationRow", "Shot", "Solution", "default_runner",
           "evaluate", "simulate", "solve"]
