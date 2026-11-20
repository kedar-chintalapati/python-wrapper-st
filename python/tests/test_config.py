"""Config validation, argument building, and drift checks against the LOST executable's options."""

from __future__ import annotations

import math
import re
import unittest
from dataclasses import fields, replace
from pathlib import Path

from lost_api import (
    AttitudeConfig,
    Camera,
    CentroidConfig,
    ComparisonConfig,
    DatabaseConfig,
    GenerationConfig,
    LostBinary,
    LostConfigError,
    LostError,
    StarIdConfig,
)
from lost_api.config import flag_fields, format_value

# Options the runner sets itself instead of exposing as config fields.
RUNNER_FLAGS = {"help", "png", "image-dir", "generate", "database", "output"}
RUNNER_FLAG_PREFIXES = ("plot-", "print-", "compare-")


def lost_options() -> dict[str, str | None] | None:
    """``{option: default}`` from ``lost database --help`` and ``lost pipeline --help``.

    The default is the text LOST prints in brackets, ``"false"`` for on/off flags, or ``None``
    when it prints none. Returns ``None`` when no LOST executable is available.
    """
    try:
        binary = LostBinary(auto_build=False)
        texts = [binary.help_text("database"), binary.help_text("pipeline")]
    except LostError:
        return None
    options: dict[str, str | None] = {}
    for text in texts:
        for line in text.splitlines():
            # option lines are indented a little; wrapped description lines a lot
            if not re.match(r"^ {1,20}(?:-\w, +)?--[a-z]", line):
                continue
            head = re.split(r" {2,}", re.sub(r"^-\w, +", "", line.strip()))[0]
            tokens = head.split()
            names = [t.rstrip(",") for t in tokens if t.startswith("--")]
            rest = " ".join(t for t in tokens if not t.startswith("--"))
            defaults = re.findall(r"\[([^\]]*)\]", rest)
            if not rest:
                default = "false"      # a bare on/off flag
            else:
                default = defaults[-1] if defaults else None
            options[names[0][2:]] = default
    return options


OPTIONS = lost_options()


def parse_lost_default(text: str):
    if text in ("true", "false"):
        return text == "true"
    return float(text)


@unittest.skipIf(OPTIONS is None, "no LOST executable found; run `make release`")
class CliDriftTests(unittest.TestCase):
    def test_every_lost_option_is_handled(self) -> None:
        mapped = {flag for _, _, flag, _ in flag_fields()}
        unhandled = [
            name for name in OPTIONS
            if name not in mapped and name not in RUNNER_FLAGS
            and not name.startswith(RUNNER_FLAG_PREFIXES)
        ]
        self.assertEqual(unhandled, [], "New LOST options need a config field (or a runner rule)")

    def test_every_python_flag_exists_in_lost(self) -> None:
        unknown = [flag for _, _, flag, _ in flag_fields() if flag not in OPTIONS]
        self.assertEqual(unknown, [])

    def test_python_defaults_match_lost_defaults(self) -> None:
        for cls, name, flag, default in flag_fields():
            metadata = next(f.metadata for f in fields(cls) if f.name == name)
            expected = metadata.get("lost_default", default)
            if expected is None or OPTIONS.get(flag) is None:
                continue
            with self.subTest(f"{cls.__name__}.{name} (--{flag})"):
                actual = parse_lost_default(OPTIONS[flag])
                if isinstance(expected, bool):
                    self.assertEqual(bool(actual), expected)
                else:
                    self.assertTrue(math.isclose(float(actual), float(expected)),
                                    f"LOST default {actual!r} != Python {expected!r}")


class CameraTests(unittest.TestCase):
    def test_default_is_lost_default_fov(self) -> None:
        self.assertEqual(Camera().to_args(), [])
        self.assertAlmostEqual(Camera().fov_x_deg(1024), 20.0)

    def test_fov_args(self) -> None:
        self.assertEqual(Camera.from_fov(15).to_args(), ["--fov", "15.0"])

    def test_optics_args_and_focal_length(self) -> None:
        camera = Camera.from_optics(49, 22.2)
        self.assertEqual(camera.to_args(), ["--focal-length", "49.0", "--pixel-size", "22.2"])
        self.assertAlmostEqual(camera.focal_length_px(1000), 49 * 1000 / 22.2)

    def test_focal_length_matches_lost_formula(self) -> None:
        self.assertAlmostEqual(Camera(fov_deg=20).focal_length_px(1024),
                               1024 / 2 / math.tan(math.radians(10)))

    def test_rejects_mixed_and_partial_settings(self) -> None:
        with self.assertRaises(LostConfigError):
            Camera(fov_deg=20, focal_length_mm=49, pixel_size_um=22.2)
        with self.assertRaises(LostConfigError):
            Camera(focal_length_mm=49)
        with self.assertRaises(LostConfigError):
            Camera(fov_deg=0)


class GenerationConfigTests(unittest.TestCase):
    def test_args_include_every_setting_and_image_count(self) -> None:
        args = GenerationConfig(seed=5).to_args(3)
        self.assertEqual(args[:2], ["--generate", "3"])
        self.assertIn("--generate-seed", args)
        self.assertEqual(args[args.index("--generate-seed") + 1], "5")
        # booleans are one token: LOST's parser rejects `--flag false`
        self.assertIn("--generate-shot-noise=true", args)
        self.assertIn("--generate-centroids-only=false", args)

    def test_interesting_threshold_only_when_set(self) -> None:
        self.assertNotIn("--generate-interesting-threshold", GenerationConfig().to_args())
        args = GenerationConfig(interesting_threshold=0.01).to_args()
        self.assertEqual(args[args.index("--generate-interesting-threshold") + 1], "0.01")

    def test_extra_options_pass_through(self) -> None:
        args = GenerationConfig(extra_options={
            "generate-obstruct": 2, "--generate-obstructInFrame": True, "generate-flag": None,
        }).to_args()
        self.assertEqual(args[-4:], ["--generate-obstruct", "2", "--generate-obstructInFrame=true",
                                     "--generate-flag"])

    def test_validation_reports_every_problem(self) -> None:
        with self.assertRaises(LostConfigError) as caught:
            GenerationConfig(oversampling=3, de_deg=91, false_max_mag=9, exposure=0)
        message = str(caught.exception)
        for fragment in ("oversampling", "de_deg", "false_max_mag", "exposure"):
            self.assertIn(fragment, message)

    def test_type_checks(self) -> None:
        for bad in ({"x_resolution": 10.5}, {"shot_noise": 1}, {"seed": 2**31},
                    {"read_noise_stddev": float("nan")}, {"false_stars": True}):
            with self.subTest(bad), self.assertRaises(LostConfigError):
                GenerationConfig(**bad)

    def test_replace_revalidates(self) -> None:
        with self.assertRaises(LostConfigError):
            replace(GenerationConfig(), spread_stddev=-1)

    def test_has_image(self) -> None:
        self.assertTrue(GenerationConfig().has_image)
        self.assertFalse(GenerationConfig(centroids_only=True).has_image)


class StageConfigTests(unittest.TestCase):
    def test_algorithm_choices(self) -> None:
        for cls in (CentroidConfig, StarIdConfig, AttitudeConfig):
            with self.subTest(cls.__name__), self.assertRaises(LostConfigError):
                cls(algorithm="nope")

    def test_centroid_args_skip_unset(self) -> None:
        self.assertEqual(CentroidConfig().to_args(), ["--centroid-algo", "cog"])
        self.assertEqual(CentroidConfig(magnitude_filter=5, brightest_only=10).to_args(),
                         ["--centroid-algo", "cog", "--centroid-mag-filter", "5",
                          "--centroid-filter-brightest", "10"])

    def test_star_id_args(self) -> None:
        args = StarIdConfig(algorithm="gv").to_args(Path("/tmp/db.dat"))
        self.assertEqual(args[:4], ["--database", str(Path("/tmp/db.dat")), "--star-id-algo", "gv"])
        with self.assertRaises(LostConfigError):
            StarIdConfig(database=42)  # type: ignore[arg-type]
        with self.assertRaises(LostConfigError):
            StarIdConfig(max_mismatch_probability=0)

    def test_tetra_options_only_when_set(self) -> None:
        self.assertFalse(any("tetra" in a for a in StarIdConfig().to_args(Path("db"))))
        args = StarIdConfig(algorithm="tetra", tetra_pairing="centroid-radius",
                            tetra_pattern_match_tolerance=0.002).to_args(Path("db"))
        self.assertIn("--tetra-pairing", args)
        self.assertEqual(args[args.index("--tetra-pattern-match-tolerance") + 1], "0.002")
        with self.assertRaises(LostConfigError):
            StarIdConfig(tetra_pairing="nope")

    def test_comparison_args(self) -> None:
        self.assertEqual(ComparisonConfig().to_args(),
                         ["--centroid-compare-threshold", "2.0",
                          "--attitude-compare-threshold", "1.0"])


class DatabaseConfigTests(unittest.TestCase):
    def test_args(self) -> None:
        args = DatabaseConfig().to_args("/tmp/out.dat")
        self.assertEqual(args[0], "database")
        self.assertEqual(args[-2:], ["--output", "/tmp/out.dat"])
        # --kvector and --tetra are bare flags: LOST rejects --tetra=false
        self.assertIn("--kvector", args)
        self.assertFalse(any(a.startswith("--tetra") for a in args))
        self.assertNotIn("--min-mag", args)
        self.assertIn("--min-mag", DatabaseConfig(min_mag=6).to_args("x"))

    def test_section_options_only_with_their_section(self) -> None:
        # LOST rejects --kvector-* without --kvector, and --tetra-* without --tetra
        kvector_only = DatabaseConfig().to_args("x")
        self.assertIn("--kvector-max-distance", kvector_only)
        self.assertNotIn("--tetra-max-fov", kvector_only)
        tetra_only = DatabaseConfig(kvector=False, tetra=True, tetra_max_fov_deg=25).to_args("x")
        self.assertNotIn("--kvector-max-distance", tetra_only)
        self.assertEqual(tetra_only[tetra_only.index("--tetra-max-fov") + 1], "25")
        with self.assertRaises(LostConfigError):
            DatabaseConfig(kvector=False)

    def test_cache_key(self) -> None:
        base = DatabaseConfig()
        self.assertEqual(base.cache_key("a"), DatabaseConfig().cache_key("a"))
        self.assertNotEqual(base.cache_key("a"), base.cache_key("b"))
        self.assertNotEqual(base.cache_key("a"), DatabaseConfig(max_stars=10).cache_key("a"))
        self.assertEqual(hash(base), hash(DatabaseConfig()))

    def test_validation(self) -> None:
        with self.assertRaises(LostConfigError):
            DatabaseConfig(kvector_min_distance_deg=20, kvector_max_distance_deg=10)
        with self.assertRaises(LostConfigError):
            DatabaseConfig(max_stars=0)


class FormatValueTests(unittest.TestCase):
    def test_round_trip_precision(self) -> None:
        value = 0.1 + 0.2
        self.assertEqual(float(format_value(value)), value)

    def test_bools_and_paths(self) -> None:
        self.assertEqual(format_value(True), "true")
        self.assertEqual(format_value(False), "false")
        self.assertEqual(format_value(Path("/a/b")), str(Path("/a/b")))


if __name__ == "__main__":
    unittest.main()
