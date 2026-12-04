"""Checking an attitude against the sky, independently of how it was found.

Star identification can return a confident but wrong answer (see "Known issue" in the README).
:func:`check_attitude` asks a question the identification step did not: if this attitude is
right, the brightest catalog stars it puts in view should have been detected. On LOST's own
generated images, correct attitudes saw at least 4 of the 5 brightest predicted stars and
confidently wrong ones at most 2, so ``trusted`` requires 3.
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
    from .results import PipelineResult

_EDGE_MARGIN_PX = 3.0


@dataclass(frozen=True)
class PredictedStar:
    """A catalog star the attitude puts in view, and whether a detected centroid was near it."""

    catalog_id: int
    magnitude: float
    x: float
    y: float
    seen: bool


@dataclass(frozen=True)
class AttitudeCheck:
    """Result of :func:`check_attitude`.

    ``predicted`` lists the brightest catalog stars the attitude puts in the image, brightest
    first. ``trusted`` is true when at least ``min_seen`` of them were detected.
    """

    predicted: tuple[PredictedStar, ...]
    min_seen: int
    radius_px: float

    @property
    def seen(self) -> int:
        return sum(star.seen for star in self.predicted)

    @property
    def trusted(self) -> bool:
        return len(self.predicted) >= self.min_seen and self.seen >= self.min_seen

    def __str__(self) -> str:
        verdict = "trusted" if self.trusted else "not trusted"
        return f"{verdict}: {self.seen} of the {len(self.predicted)} brightest expected stars seen"


def check_attitude(result: "PipelineResult", catalog_path: str | os.PathLike, *,
                   brightest: int = 5, radius_px: float = 4.0,
                   min_seen: int = 3) -> AttitudeCheck | None:
    """Check ``result.attitude`` by predicting where the brightest catalog stars should appear.

    The ``brightest`` catalog stars that the attitude places inside the image are each looked for
    among the detected centroids, within ``radius_px`` pixels. ``None`` if there is no attitude.
    """
    if result.attitude is None:
        return None
    resolution = result.resolution
    if resolution is None:
        raise LostConfigError("Cannot check an attitude without knowing the image size.")
    width, height = resolution
    camera = result.camera or Camera()
    focal = camera.focal_length_px(width)
    detected = result.actual_centroids or result.input_centroids
    rotation = _rotation_matrix(result.attitude.quaternion)
    predicted: list[PredictedStar] = []
    for vector, magnitude, catalog_id in _catalog(Path(catalog_path)):
        x_cam, y_cam, z_cam = (sum(r * v for r, v in zip(row, vector)) for row in rotation)
        if x_cam <= 0:
            continue
        x = -y_cam * focal / x_cam + width / 2
        y = -z_cam * focal / x_cam + height / 2
        if not (_EDGE_MARGIN_PX <= x <= width - _EDGE_MARGIN_PX
                and _EDGE_MARGIN_PX <= y <= height - _EDGE_MARGIN_PX):
            continue
        seen = any(math.hypot(c.x - x, c.y - y) <= radius_px for c in detected)
        predicted.append(PredictedStar(catalog_id, magnitude, x, y, seen))
        if len(predicted) == brightest:
            break
    return AttitudeCheck(tuple(predicted), min_seen=min_seen, radius_px=radius_px)


def _rotation_matrix(q: tuple[float, float, float, float]) -> tuple[tuple[float, ...], ...]:
    """Matrix of ``v -> q v q*``, the rotation LOST applies from the sky into the camera frame."""
    norm = math.sqrt(sum(c * c for c in q))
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
