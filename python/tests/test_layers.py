"""The three layers (raw, pipeline, tasks), the attitude check, and passing objects between them.

The integration half is skipped unless a LOST executable can be found, like test_integration.
"""

from __future__ import annotations

import math
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from lost_api import (
    Attitude,
    Camera,
    DatabaseConfig,
    GenerationConfig,
    LostConfigError,
    LostRunner,
    PipelineResult,
    pipeline,
    raw,
    tasks,
)
from lost_api.checks import check_attitude
from lost_api.results import Centroid
from test_integration import BINARY

IDENTITY = Attitude(0.0, 0.0, 0.0, (1.0, 0.0, 0.0, 0.0))


def _result(attitude: Attitude | None, centroids: tuple[Centroid, ...]) -> PipelineResult:
    return PipelineResult(command=("lost",), output_dir=Path("."), stdout="", stderr="",
                          metrics={}, centroid_comparison=None, star_id_comparison=None,
                          attitude_comparison=None, timing={}, attitude=attitude,
                          actual_centroids=centroids, camera=Camera(fov_deg=20),
                          generation=GenerationConfig(x_resolution=100, y_resolution=100))


class CheckTests(unittest.TestCase):
    """check_attitude on a hand-made catalog, with the identity attitude (boresight RA 0, DE 0)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="lost_api_check_"))
        cls.catalog = cls.tmp / "catalog.tsv"
        # Five stars near the boresight (brightest first in magnitude), one behind the camera.
        rows = [(0.0, 0.0, 1, 1.0), (2.0, 0.0, 2, 2.0), (0.0, 2.0, 3, 3.0), (-2.0, 0.0, 4, 4.0),
                (0.0, -2.0, 5, 5.0), (180.0, 0.0, 6, 0.5)]
        cls.catalog.write_text("".join(f"{ra % 360:.6f}|{de:+.6f}|{hr}| |{mag}\n"
                                       for ra, de, hr, mag in rows), encoding="utf-8")
        focal = Camera(fov_deg=20).focal_length_px(100)
        cls.positions = {}
        for ra, de, hr, _ in rows[:5]:
            x, y = math.radians(ra), math.radians(de)
            vector = (math.cos(x) * math.cos(y), math.sin(x) * math.cos(y), math.sin(y))
            cls.positions[hr] = (-vector[1] * focal / vector[0] + 50,
                                 -vector[2] * focal / vector[0] + 50)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def centroids(self, *ids: int) -> tuple[Centroid, ...]:
        return tuple(Centroid(i, *self.positions[hr]) for i, hr in enumerate(ids))

    def test_all_seen_is_trusted(self) -> None:
        check = check_attitude(_result(IDENTITY, self.centroids(1, 2, 3, 4, 5)), self.catalog)
        self.assertEqual([s.catalog_id for s in check.predicted], [1, 2, 3, 4, 5])
        self.assertEqual(check.seen, 5)
        self.assertTrue(check.trusted)

    def test_threshold(self) -> None:
        self.assertTrue(check_attitude(_result(IDENTITY, self.centroids(1, 4, 5)),
                                       self.catalog).trusted)
        self.assertFalse(check_attitude(_result(IDENTITY, self.centroids(4, 5)),
                                        self.catalog).trusted)

    def test_wrong_attitude_is_not_trusted(self) -> None:
        turned = Attitude(0, 0, 0, (math.cos(math.radians(5)), 0.0, 0.0, math.sin(math.radians(5))))
        check = check_attitude(_result(turned, self.centroids(1, 2, 3, 4, 5)), self.catalog)
        self.assertFalse(check.trusted)

    def test_no_attitude(self) -> None:
        self.assertIsNone(check_attitude(_result(None, ()), self.catalog))


class TaskHelperTests(unittest.TestCase):
    def test_unknown_generation_option(self) -> None:
        with self.assertRaisesRegex(LostConfigError, "read_noise"):
            tasks.simulate(read_noise=0.1)

    def test_unknown_method(self) -> None:
        with self.assertRaisesRegex(LostConfigError, "Unknown method"):
            tasks.solve("unused.png", method="magic")

    def test_unknown_vary_field(self) -> None:
        with self.assertRaisesRegex(LostConfigError, "vary"):
            tasks.evaluate(vary={"noise": [0.1]})

    def test_attitude_forms(self) -> None:
        base = GenerationConfig()
        self.assertEqual(tasks._with_attitude(base, (10, 20)).roll_deg, 0.0)
        self.assertEqual(tasks._with_attitude(base, (10, 20, 30)).roll_deg, 30)
        self.assertTrue(tasks._with_attitude(base, "random").random_attitudes)
        with self.assertRaises(LostConfigError):
            tasks._with_attitude(base, (1,))

    def test_database_for_camera(self) -> None:
        self.assertEqual(DatabaseConfig.for_camera(Camera(), (1024, 1024)), DatabaseConfig())
        wide = DatabaseConfig.for_camera(Camera(fov_deg=40), (1024, 1024))
        self.assertGreaterEqual(wide.kvector_max_distance_deg,
                                Camera(fov_deg=40).fov_diagonal_deg(1024, 1024))
        tetra = DatabaseConfig.for_camera(Camera(fov_deg=20), (1024, 1024), "tetra")
        self.assertTrue(tetra.tetra)
        self.assertFalse(tetra.kvector)
        self.assertEqual(tetra.tetra_max_fov_deg, 25)

    def test_pipeline_layer_is_the_top_level(self) -> None:
        import lost_api

        self.assertIs(pipeline.LostRunner, lost_api.LostRunner)
        self.assertIs(pipeline.GenerationConfig, lost_api.GenerationConfig)


@unittest.skipIf(BINARY is None, "no LOST executable found; run `make release`")
class LayerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="lost_api_layers_")).resolve()
        cls.runner = LostRunner(BINARY, work_dir=cls.tmp / "work", cache_dir=cls.tmp / "cache")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.runner.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_projection_matches_lost(self) -> None:
        result = self.runner.generate(GenerationConfig(x_resolution=512, y_resolution=512, seed=5))
        result = replace(result, attitude=result.expected_attitude)  # project the truth
        check = check_attitude(result, BINARY.catalog_path, brightest=50)
        truth = {c.catalog_id: c for c in result.expected_centroids if c.catalog_id}
        matched = [p for p in check.predicted if p.catalog_id in truth]
        self.assertGreater(len(matched), 20)
        for star in matched:
            expected = truth[star.catalog_id]
            self.assertAlmostEqual(star.x, expected.x, places=3)
            self.assertAlmostEqual(star.y, expected.y, places=3)

    def test_simulate_then_solve(self) -> None:
        shot = tasks.simulate(seed=3, runner=self.runner)
        self.assertIsNotNone(shot.truth)
        fix = shot.solve(runner=self.runner)
        self.assertTrue(fix.found)
        self.assertTrue(fix.trusted)
        self.assertTrue(fix.correct)
        self.assertEqual(fix.wrong_ids, 0)
        self.assertEqual(fix.result.source, "generated")
        saved = shot.save(self.tmp / "kept" / "shot.png")
        self.assertEqual(saved.read_bytes(), shot.path.read_bytes())

    def test_solve_accepts_every_image_form(self) -> None:
        shot = tasks.simulate(seed=3, runner=self.runner)
        for image in (shot, shot.result, str(shot.path), shot.load_image()):
            fix = tasks.solve(image, runner=self.runner)
            self.assertTrue(fix.trusted, msg=type(image))
        self.assertIsNone(tasks.solve(str(shot.path), runner=self.runner).error_deg)
        self.assertIsNotNone(tasks.solve(shot, runner=self.runner).error_deg)

    def test_camera_travels_with_the_image(self) -> None:
        narrow = Camera(fov_deg=15)
        shot = tasks.simulate(narrow, seed=3, exposure=1.0, runner=self.runner)
        result = self.runner.identify(shot)  # no camera given: the shot's is used
        self.assertEqual(result.camera, narrow)
        self.assertIn("15", result.args[result.args.index("--fov") + 1])
        self.assertLess(result.attitude.angle_to(shot.truth), 0.1)

    def test_raw_reruns_a_pipeline_result(self) -> None:
        result = self.runner.generate(GenerationConfig(seed=8))
        out = raw.run(result.args, cwd=result.output_dir, lost=BINARY)
        self.assertEqual(out.args, result.args)
        again = raw.read_output(result.output_dir / "expected_attitude.txt")
        self.assertAlmostEqual(again["expected_attitude_ra"], result.expected_attitude.ra_deg)
        text = raw.run("pipeline --generate 1 --print-expected-attitude -", lost=BINARY).stdout
        self.assertIn("expected_attitude_ra", text)

    def test_evaluate(self) -> None:
        report = tasks.evaluate(images=4, vary={"read_noise_stddev": [0.0, 0.05]},
                                runner=self.runner, workers=2)
        self.assertEqual(len(report.rows), 2)
        for row in report.rows:
            self.assertEqual(row.images, 4)
            self.assertEqual(row.correct + row.wrong + row.no_answer + row.failed, 4)
            self.assertEqual(row.wrong_but_trusted, 0)
        self.assertIn("read_noise_stddev", str(report))


if __name__ == "__main__":
    unittest.main()
