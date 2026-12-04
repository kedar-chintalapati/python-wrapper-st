"""Checking an attitude against the sky, independently of how it was found.

Star identification can return a confident but wrong answer (see "Known issue" in the README).
:func:`check_attitude` asks a question the identification step did not: if this attitude is
right, the brightest catalog stars it puts in view should have been detected. It is a heuristic
measured on LOST's generated images, not a guarantee; see the README for the numbers.
"""

from __future__ import annotations

import math
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .config import Camera
from .errors import LostConfigError

if TYPE_CHECKING:
    from .results import Centroid, PipelineResult

#: Predicted stars closer than this to the image edge are skipped (their centroids are unreliable).
EDGE_MARGIN_PX = 3.0


@dataclass(frozen=True)
class PredictedStar:
    """A catalog star the attitude puts in view, and whether a detected centroid matched it."""

    catalog_id: int
    magnitude: float
    x: float
    y: float
    seen: bool


@dataclass(frozen=True)
class AttitudeCheck:
    """Result of :func:`check_attitude`.

    ``predicted`` lists the brightest catalog stars the attitude puts in the image, brightest
    first. ``passed`` is true when at least ``min_seen`` of them were matched, each to a different
    detected centroid.
    """

    predicted: tuple[PredictedStar, ...]
    min_seen: int
    radius_px: float

    @property
    def seen(self) -> int:
        return sum(star.seen for star in self.predicted)

    @property
    def passed(self) -> bool:
        return self.seen >= self.min_seen

    def __str__(self) -> str:
        verdict = "passed check" if self.passed else "failed check"
        return f"{verdict}: {self.seen} of the {len(self.predicted)} brightest expected stars seen"


def check_attitude(result: "PipelineResult", catalog_path: str | os.PathLike, *,
                   brightest: int = 5, radius_px: float = 4.0,
                   min_seen: int = 3) -> AttitudeCheck | None:
    """Check ``result.attitude`` by predicting where the brightest catalog stars should appear.

    The ``brightest`` catalog stars that the attitude places inside the image (at least 3 px from
    the edge) are matched, brightest first, to the nearest unused detected centroid within
    ``radius_px`` pixels. Detected centroids are ``result.actual_centroids``, or the generated
    ``input_centroids`` when the run had no centroid stage. Returns ``None`` if there is no
    attitude.
    """
    if not (isinstance(brightest, int) and brightest >= 1):
        raise LostConfigError(f"brightest must be a positive integer, got {brightest!r}")
    if not (isinstance(min_seen, int) and 1 <= min_seen <= brightest):
        raise LostConfigError(f"min_seen must be an integer from 1 to brightest, got {min_seen!r}")
    if not (isinstance(radius_px, (int, float)) and math.isfinite(radius_px) and radius_px > 0):
        raise LostConfigError(f"radius_px must be a positive number, got {radius_px!r}")
    if result.attitude is None:
        return None
    resolution = result.resolution
    if resolution is None:
        raise LostConfigError("Cannot check an attitude without knowing the image size.")
    width, height = resolution
    camera = result.camera or Camera()
    focal = camera.focal_length_px(width)
    rotation = _rotation_matrix(result.attitude.quaternion)
    if rotation is None:  # zero or non-finite quaternion: nothing sensible to predict
        return AttitudeCheck((), min_seen=min_seen, radius_px=radius_px)
    unused = [c for c in _detections(result) if math.isfinite(c.x) and math.isfinite(c.y)]
    predicted: list[PredictedStar] = []
    for vector, magnitude, catalog_id in _catalog(Path(catalog_path)):
        x_cam, y_cam, z_cam = (sum(r * v for r, v in zip(row, vector)) for row in rotation)
        if x_cam <= 0:
            continue
        x = -y_cam * focal / x_cam + width / 2
        y = -z_cam * focal / x_cam + height / 2
        if not (EDGE_MARGIN_PX <= x <= width - EDGE_MARGIN_PX
                and EDGE_MARGIN_PX <= y <= height - EDGE_MARGIN_PX):
            continue
        nearest = min(unused, key=lambda c: math.hypot(c.x - x, c.y - y), default=None)
        seen = nearest is not None and math.hypot(nearest.x - x, nearest.y - y) <= radius_px
        if seen:
            unused.remove(nearest)
        predicted.append(PredictedStar(catalog_id, magnitude, x, y, seen))
        if len(predicted) == brightest:
            break
    return AttitudeCheck(tuple(predicted), min_seen=min_seen, radius_px=radius_px)


def _detections(result: "PipelineResult") -> tuple["Centroid", ...]:
    """The centroids the image actually yielded."""
    if result.stages and "centroid" not in result.stages:
        return result.input_centroids  # star ID ran on the generated centroids
    return result.actual_centroids


def _rotation_matrix(q: tuple[float, ...]) -> tuple[tuple[float, ...], ...] | None:
    """Matrix of ``v -> q v q*``, the rotation LOST applies from the sky into the camera frame."""
    norm = math.sqrt(sum(c * c for c in q))
    if not math.isfinite(norm) or norm == 0:
        return None
    w, x, y, z = (c / norm for c in q)
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
        (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
        (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)),
    )


_catalogs: dict[tuple[str, int], list[tuple[tuple[float, float, float], float, int]]] = {}
_catalogs_lock = threading.Lock()


def _catalog(path: Path) -> list[tuple[tuple[float, float, float], float, int]]:
    """Unit vectors, magnitudes and IDs of LOST's catalog, brightest first (cached)."""
    key = (str(path.resolve()), path.stat().st_mtime_ns)
    with _catalogs_lock:
        if key not in _catalogs:
            stars = []
            with open(path, encoding="utf-8") as handle:
                for line in handle:
                    parts = line.split("|")
                    if len(parts) < 5:
                        continue
                    ra, de = math.radians(float(parts[0])), math.radians(float(parts[1]))
                    cos_de = math.cos(de)
                    vector = (math.cos(ra) * cos_de, math.sin(ra) * cos_de, math.sin(de))
                    stars.append((vector, float(parts[4]), int(parts[2])))
            stars.sort(key=lambda star: star[1])
            _catalogs[key] = stars
        return _catalogs[key]
