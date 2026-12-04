"""Layer 3, tasks: answers from a camera and an image, with no LOST knowledge needed.

Databases, algorithm parameters and output files are chosen for you, and every answer is checked
against the sky::

    from lost_api import tasks

    shot = tasks.simulate(read_noise_stddev=0.1, seed=3)   # a synthetic image with its truth
    fix = shot.solve()                                       # or tasks.solve("sky.png", camera)
    print(fix.attitude, fix.passed_check, fix.error_deg)
    print(tasks.evaluate(images=30, vary={"read_noise_stddev": [0.05, 0.15]}))

Every object here keeps the pipeline-layer result it was built from in ``.result``, and every
function takes a ``runner=`` (a :class:`~lost_api.LostRunner`) and lower-level configs, so you
can drop down a layer for one step without rewriting the rest.
"""

from __future__ import annotations

import atexit
import itertools
import math
import os
import shutil
import threading
from dataclasses import dataclass, field, fields, replace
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
from .images import GrayImage, as_gray_image, png_size
from .results import Attitude, Centroid, PipelineResult, StarIdComparison
from .runner import LostRunner, result_of

#: Star-identification methods by name. LOST's own codes (``py``, ``gv``) work too.
METHODS = {"pyramid": "py", "tetra": "tetra", "geometric-voting": "gv", "py": "py", "gv": "gv"}

_GENERATION_FIELDS = {f.name for f in fields(GenerationConfig)}
_COMPARISON = ComparisonConfig()

# --------------------------------------------------------------------------------------------
# The shared runner
# --------------------------------------------------------------------------------------------

_default: LostRunner | None = None
_default_pid: int | None = None
_default_lock = threading.Lock()


def default_runner() -> LostRunner:
    """The runner task functions use when not given one. Its files are deleted at exit."""
    global _default, _default_pid
    with _default_lock:
        if _default is None or _default_pid != os.getpid():  # a forked child gets its own
            _default, _default_pid = LostRunner(), os.getpid()
            atexit.register(_close_if_owner, _default, _default_pid)
        return _default


def _close_if_owner(runner: LostRunner, pid: int) -> None:
    if os.getpid() == pid:
        runner.close()


def _reset_after_fork() -> None:
    global _default, _default_pid, _default_lock
    _default, _default_pid, _default_lock = None, None, threading.Lock()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_reset_after_fork)


# --------------------------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Shot:
    """A simulated image together with the truth it was generated from."""

    result: PipelineResult
    runner: LostRunner | None = field(default=None, compare=False, repr=False)

    @property
    def camera(self) -> Camera:
        return self.result.camera or Camera()

    @property
    def path(self) -> Path:
        """The PNG. It lives in the runner's temporary folder: :meth:`save` it to keep it."""
        return self.result.image_path  # type: ignore[return-value]  (simulate always renders)

    @property
    def truth(self) -> Attitude:
        """The attitude the image was generated at."""
        return self.result.expected_attitude  # type: ignore[return-value]

    @property
    def stars(self) -> tuple[Centroid, ...]:
        """Where each catalog star landed in the image, with its catalog ID."""
        return self.result.expected_centroids

    def load_image(self) -> Any:
        """The pixels: a numpy array if numpy is installed, else a GrayImage."""
        return self.result.load_image()

    def save(self, path: str | os.PathLike) -> Path:
        """Copy the PNG to ``path`` and return the new path."""
        target = Path(path).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.path, target)
        return target

    def solve(self, method: str | None = None, **options: Any) -> "Solution":
        """:func:`solve` on this shot, with the runner that made it unless ``runner=`` is given."""
        options.setdefault("runner", self.runner)
        return solve(self, method=method, **options)

    def __str__(self) -> str:
        return f"Shot of {len(self.stars)} stars at {_format_attitude(self.truth)}"


@dataclass(frozen=True)
class Solution:
    """An attitude found from an image, and whether it passed the check against the sky.

    ``passed_check`` comes from :func:`lost_api.checks.check_attitude`. ``error_deg``,
    ``correct`` and ``wrong_ids`` need a simulated image and are ``None`` otherwise.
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
    def passed_check(self) -> bool | None:
        """``False`` when nothing was found, ``None`` when unchecked (``check=False``)."""
        if not self.found:
            return False
        return None if self.check is None else self.check.passed

    @property
    def stars(self) -> tuple[Centroid, ...]:
        """The detected stars that were identified, with their catalog IDs."""
        return self.result.identified_stars

    @property
    def error_deg(self) -> float | None:
        """Angle between the attitude found and the truth."""
        return self.result.attitude_error_deg

    @property
    def correct(self) -> bool | None:
        """Whether the attitude is within 1 degree of the truth."""
        if self.error_deg is None:
            return None
        return self.error_deg <= _COMPARISON.attitude_threshold_deg

    @property
    def wrong_ids(self) -> int | None:
        """How many identified stars got the wrong catalog ID."""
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
    """Outcomes for one method and one combination of the varied settings.

    ``solutions`` has one entry per image, in seed order: a :class:`Solution`, or the
    :class:`~lost_api.LostError` raised when LOST itself failed on that image.
    """

    method: str
    settings: Mapping[str, Any]
    solutions: tuple[Solution | LostError, ...]

    def _found(self) -> list[Solution]:
        return [s for s in self.solutions if isinstance(s, Solution) and s.found]

    @property
    def images(self) -> int:
        return len(self.solutions)

    @property
    def correct(self) -> int:
        """Answers within 1 degree of the truth."""
        return sum(bool(s.correct) for s in self._found())

    @property
    def wrong(self) -> int:
        """Answers more than 1 degree off."""
        return sum(s.correct is False for s in self._found())

    @property
    def no_answer(self) -> int:
        return sum(isinstance(s, Solution) and not s.found for s in self.solutions)

    @property
    def unscored(self) -> int:
        """Answers found but impossible to score (no truth, or a broken attitude)."""
        return sum(s.correct is None for s in self._found())

    @property
    def failed(self) -> int:
        """Images where LOST itself failed."""
        return sum(isinstance(s, LostError) for s in self.solutions)

    @property
    def wrong_passed_check(self) -> int:
        """Wrong answers the check did not catch."""
        return sum(s.correct is False and bool(s.passed_check) for s in self._found())

    @property
    def correct_failed_check(self) -> int:
        """Correct answers the check rejected."""
        return sum(bool(s.correct) and s.passed_check is False for s in self._found())

    @property
    def mean_correct_error_deg(self) -> float | None:
        """Mean attitude error of the correct answers only; ``None`` if there are none."""
        errors = [s.error_deg for s in self._found() if s.correct]
        return sum(errors) / len(errors) if errors else None

    def record(self) -> dict[str, Any]:
        """This row as a flat dict: the method, each varied setting, then the counts."""
        return {"method": self.method, **self.settings, "images": self.images,
                "correct": self.correct, "wrong": self.wrong, "no_answer": self.no_answer,
                "unscored": self.unscored, "failed": self.failed,
                "wrong_passed_check": self.wrong_passed_check,
                "correct_failed_check": self.correct_failed_check,
                "mean_correct_error_deg": self.mean_correct_error_deg}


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
        lines = ["  ".join(c.ljust(w) for c, w in zip(columns, widths)).rstrip()]
        lines += ["  ".join(v.ljust(w) for v, w in zip(row, widths)).rstrip() for row in cells]
        return "\n".join(lines)


# --------------------------------------------------------------------------------------------
# Tasks
# --------------------------------------------------------------------------------------------


def simulate(camera: Camera | None = None, attitude: Any = None, *,
             generation: GenerationConfig | None = None, runner: LostRunner | None = None,
             **options: Any) -> Shot:
    """Generate a synthetic star image and its truth.

    Settings are applied in order: ``generation`` (default ``GenerationConfig()``, LOST's own
    defaults), then ``options`` (any GenerationConfig fields, e.g. ``read_noise_stddev``, ``seed``,
    ``x_resolution``), then ``attitude``: ``(ra_deg, de_deg)`` (roll 0), ``(ra_deg, de_deg,
    roll_deg)``, an :class:`~lost_api.Attitude`, or ``"random"``. ``None`` keeps the attitude
    already set, which by default is LOST's (RA 88, DE 7: Orion).
    """
    config = _with_attitude(_generation(generation or GenerationConfig(), options), attitude)
    if config.centroids_only or "generate-centroids-only" in config.extra_options:
        raise LostConfigError("simulate renders an image; for centroids_only generation use the "
                              "pipeline layer (LostRunner.generate)")
    lost = runner or default_runner()
    return Shot(lost.generate(config, camera), lost)


def solve(image: Any, camera: Camera | None = None, *, method: str | None = None,
          centroid: CentroidConfig | None = None, star_id: StarIdConfig | None = None,
          attitude: AttitudeConfig | None = None, check: bool = True,
          runner: LostRunner | None = None) -> Solution:
    """Find the attitude of ``image`` and check it against the sky.

    ``image`` is a :class:`Shot`, a :class:`Solution`, a :class:`~lost_api.PipelineResult`, a PNG
    path, a numpy array or a GrayImage. A result's own camera is used unless ``camera`` is given;
    for a bare path or array ``camera`` is required. A result's truth, when it has one, is used to
    score the answer (``error_deg``, ``wrong_ids``).

    ``method`` is ``"pyramid"`` (the default), ``"tetra"`` or ``"geometric-voting"``; a database
    suited to the camera is built and cached. Or pass a pipeline ``star_id`` config instead (its
    database, if set, is used as is). ``centroid`` and ``attitude`` override those stages, which
    otherwise use their defaults.
    """
    source = result_of(image)
    if source is not None:
        if source.image_path is None or not source.image_path.is_file():
            raise LostConfigError(f"The image of this result is gone ({source.image_path}); its "
                                  "runner was probably closed. Shot.save() keeps a copy.")
        pixels: Any = source.image_path
        camera = camera or source.camera
    else:
        pixels = image
        if isinstance(pixels, (str, os.PathLike)):
            pixels = Path(pixels).expanduser()
        else:
            pixels = as_gray_image(pixels)
    if camera is None:
        raise LostConfigError("solve needs the camera for a bare image: pass camera=Camera(...), "
                              "e.g. Camera.from_fov(20)")
    stages = dict(centroid=centroid or CentroidConfig(),
                  star_id=_star_id(method, star_id, camera, _resolution(pixels)),
                  attitude=attitude or AttitudeConfig())
    lost = runner or default_runner()
    result = lost.run_image(pixels, camera, **stages)
    if source is not None and source.expected_attitude is not None:
        result = _score(result, source, _COMPARISON.centroid_threshold_px)
    return Solution(result, lost.check_attitude(result) if check else None)


def evaluate(camera: Camera | None = None, *, methods: str | Iterable[str] = "pyramid",
             images: int = 20, vary: Mapping[str, Sequence[Any]] | None = None,
             generation: GenerationConfig | None = None, first_seed: int = 1,
             workers: int | None = None, runner: LostRunner | None = None,
             **options: Any) -> Evaluation:
    """Simulate and solve ``images`` images for each method and setting, and count the outcomes.

    Each image is rendered and scored by LOST in one run (``run_generated``). Settings are applied
    in order: ``generation`` (default: random attitudes and ``exposure=1.0``, since at LOST's
    default exposure most random fields are too dim to solve), then ``options`` (GenerationConfig
    fields), then each combination of ``vary`` (GenerationConfig field -> values to try), one row
    per method and combination. Image ``i`` of every row uses seed ``first_seed + i``, so rows
    see the same skies; ``seed`` and ``time_based_seed`` cannot be set. ``workers`` LOST processes
    run at once (default: one per CPU).
    """
    if isinstance(images, bool) or not isinstance(images, int) or images < 1:
        raise LostConfigError(f"images must be a positive integer, got {images!r}")
    lost = runner or default_runner()
    camera = camera or Camera()
    base = _generation(generation or GenerationConfig(random_attitudes=True, exposure=1.0),
                       options)
    vary = {name: list(values) for name, values in (vary or {}).items()}
    unknown = set(vary) - _GENERATION_FIELDS
    if unknown:
        raise LostConfigError(f"vary: not GenerationConfig fields: {sorted(unknown)}")
    passthrough = {key.lstrip("-") for key in base.extra_options}
    for values in vary.get("extra_options", ()):
        passthrough |= {key.lstrip("-") for key in values}
    if "seed" in vary or "seed" in options or "generate-seed" in passthrough:
        raise LostConfigError("evaluate sets seeds itself: use first_seed instead of seed")
    if passthrough & {"generate-time-based-seed", "generate-centroids-only"}:
        raise LostConfigError("evaluate controls seeding and rendering: remove "
                              "generate-time-based-seed and generate-centroids-only from "
                              "extra_options")
    if base.time_based_seed or any(vary.get("time_based_seed", ())):
        raise LostConfigError("evaluate needs fixed seeds: time_based_seed must stay False")
    if base.centroids_only or any(vary.get("centroids_only", ())):
        raise LostConfigError("evaluate solves rendered images: centroids_only must stay False; "
                              "use the pipeline layer for centroid-only experiments")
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
            rows.append(EvaluationRow(method, settings,
                                      tuple(_checked(r, lost) for r in results)))
    return Evaluation(tuple(rows))


# --------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------


def _checked(result: PipelineResult | LostError, lost: LostRunner) -> Solution | LostError:
    if isinstance(result, LostError):
        return result
    try:
        return Solution(result, lost.check_attitude(result))
    except LostError as exc:
        return exc


def _generation(base: GenerationConfig, options: Mapping[str, Any]) -> GenerationConfig:
    unknown = set(options) - _GENERATION_FIELDS
    if unknown:
        raise LostConfigError(f"Not GenerationConfig fields: {sorted(unknown)}. "
                              f"Valid: {', '.join(sorted(_GENERATION_FIELDS))}")
    return replace(base, **options) if options else base


def _with_attitude(config: GenerationConfig, attitude: Any) -> GenerationConfig:
    if attitude is None:
        return config
    if isinstance(attitude, str):
        if attitude != "random":
            raise LostConfigError(f"attitude must be 'random' or numbers, got {attitude!r}")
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


def _star_id(method: str | None, star_id: StarIdConfig | None, camera: Camera,
             resolution: tuple[int, int] | None) -> StarIdConfig:
    if star_id is not None and method is not None:
        raise LostConfigError("Pass either method or star_id, not both: star_id already names "
                              "the algorithm")
    if star_id is None:
        method = method or "pyramid"
        if method not in METHODS:
            raise LostConfigError(f"Unknown method {method!r}; choose from {sorted(METHODS)}")
        star_id = StarIdConfig(algorithm=METHODS[method])
    if star_id.database is None and resolution is not None:
        star_id = replace(star_id, database=DatabaseConfig.for_camera(camera, resolution,
                                                                      star_id.algorithm))
    return star_id


def _resolution(pixels: Path | GrayImage) -> tuple[int, int] | None:
    if isinstance(pixels, GrayImage):
        return (pixels.width, pixels.height)
    return png_size(pixels)


def _score(result: PipelineResult, truth: PipelineResult, threshold_px: float) -> PipelineResult:
    """Attach ``truth`` and score the identifications the way LOST's --compare-star-ids does.

    An identified star is correct when a true star within ``threshold_px`` has the same catalog
    ID, and incorrect otherwise.
    """
    expected = [c for c in truth.expected_centroids if c.catalog_id is not None]
    correct = incorrect = total = 0
    actual = []
    for centroid in result.actual_centroids:
        near = sorted((math.hypot(e.x - centroid.x, e.y - centroid.y), e.catalog_id)
                      for e in expected)
        ids = tuple(catalog_id for distance, catalog_id in near if distance <= threshold_px)
        total += bool(ids)
        if centroid.catalog_id is not None:
            if centroid.catalog_id in ids:
                correct += 1
            else:
                incorrect += 1
        actual.append(replace(centroid, expected_catalog_ids=ids))
    comparison = StarIdComparison(num_images_correct=int(correct > 0 and incorrect == 0),
                                  num_images_incorrect=int(incorrect > 0), num_correct=correct,
                                  num_incorrect=incorrect, num_total=total)
    return replace(result, expected_attitude=truth.expected_attitude,
                   expected_centroids=truth.expected_centroids, actual_centroids=tuple(actual),
                   star_id_comparison=comparison)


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
