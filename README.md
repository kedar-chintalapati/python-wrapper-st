# LOST Python API

A Python interface to [LOST](https://github.com/UWCubeSat/lost), the Husky Satellite Lab's open-source
star tracker. Use it to generate synthetic star images and to run the star tracker (centroiding, star
identification, attitude estimation) on generated or real images.

## How it works

- LOST is compiled into a single program, `lost`. The prebuilt wheel already contains it, along with
  the star catalog and the libraries it needs.
- Each Python call builds a `lost` command from your settings, runs it, and reads LOST's output files
  back into Python objects. You never call C++ directly.

[COMMANDS.md](COMMANDS.md) lists the exact `lost` command behind each Python function.

## Three layers

Pick a layer by what you import. Each one is built on the one below it.

| Layer | Import | You give | You get |
|---|---|---|---|
| 3. Tasks | `from lost_api import tasks` | A camera and an image | An attitude, whether to trust it, and scores on simulated images. Databases and algorithm settings are chosen for you. |
| 2. Pipeline | `from lost_api import pipeline` | Every LOST stage and option, as typed configs | Typed, parsed results. `import lost_api` gives this layer directly, as in earlier versions. |
| 1. Raw | `from lost_api import raw` | Any `lost` command line | LOST's text output, unchecked and unparsed. |

You can stay on one layer or mix them, because objects pass between layers:

- **Down.** Every tasks object keeps its pipeline result in `.result`. Every pipeline result keeps the
  exact command it ran in `.args`, ready for `raw.run(...)`.
- **Up.** Anything that takes an image accepts a PNG path, a numpy array, a `GrayImage`, or any result
  that carries an image (`Shot`, `Solution`, `PipelineResult`).
- **Context travels.** Results remember their camera, generation settings and stages, so the next call
  does not need them again.
- **Partial control.** Task functions accept pipeline configs (`centroid=`, `star_id=`, `attitude=`,
  `generation=`) and a `runner=`. You can control one step and leave the rest to the defaults.

## Install

Needs Python 3.10+ on Linux, macOS or Windows.

### Option 1: prebuilt wheel (no compiling)

A wheel is a single `.whl` file containing the API, a compiled `lost` and everything it needs. Wheels
are attached to each [release](https://github.com/kedar-chintalapati/python-wrapper-st/releases).
The current one is [v0.4.0](https://github.com/kedar-chintalapati/python-wrapper-st/releases/tag/v0.4.0):

| Your machine | Wheel |
|---|---|
| Linux or WSL, Intel/AMD (Ubuntu 20.04+, Debian 11+, RHEL 8+) | [`lost_python_api-0.4.0-py3-none-manylinux_2_28_x86_64.whl`](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.4.0/lost_python_api-0.4.0-py3-none-manylinux_2_28_x86_64.whl) |
| Linux on ARM (64-bit) | [`lost_python_api-0.4.0-py3-none-manylinux_2_28_aarch64.whl`](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.4.0/lost_python_api-0.4.0-py3-none-manylinux_2_28_aarch64.whl) |
| Windows, Intel/AMD | [`lost_python_api-0.4.0-py3-none-win_amd64.whl`](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.4.0/lost_python_api-0.4.0-py3-none-win_amd64.whl) |
| Apple Silicon Mac, macOS 15+ | No 0.4.0 wheel yet. Use the older [v0.3.1 wheel](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.3.1/lost_python_api-0.3.1-py3-none-macosx_15_0_arm64.whl) (same commands as Linux) or Option 2. |
| Intel Mac | No wheel yet. Use Option 2. |

pip can download and install the wheel in one step. Run these in a terminal.

Linux or WSL:

```bash
python3 -m venv ~/lost-env
source ~/lost-env/bin/activate
python -m pip install "lost-python-api[images] @ https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.4.0/lost_python_api-0.4.0-py3-none-manylinux_2_28_x86_64.whl"
python -m lost_api
```

Windows (PowerShell):

```powershell
py -m venv $HOME\lost-env
& $HOME\lost-env\Scripts\python.exe -m pip install "lost-python-api[images] @ https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.4.0/lost_python_api-0.4.0-py3-none-win_amd64.whl"
& $HOME\lost-env\Scripts\python.exe -m lost_api
```

The first command creates a Python environment in `lost-env` in your home folder. The second
installs the wheel into it. The last one checks the install and should end with `self-test passed`.

If you already downloaded the `.whl` file (from the table, or one someone sent you), install it from
wherever you saved it instead. Keep its name unchanged:

```bash
python -m pip install "$HOME/Downloads/lost_python_api-0.4.0-py3-none-manylinux_2_28_x86_64.whl[images]"
```

On Windows, run scripts with `& $HOME\lost-env\Scripts\python.exe run.py` (or activate the environment
with `$HOME\lost-env\Scripts\Activate.ps1` if PowerShell allows scripts).

### Option 2: from source (to change LOST or the API)

On WSL, clone into your Linux home folder (`~`), not a Windows folder under `/mnt/c`. WSL reads and
writes Windows folders very slowly: there, creating the venv alone can take several minutes and looks
stuck, and interrupting it leaves a broken venv.

```bash
sudo apt install g++ make groff xxd libcairo2-dev libeigen3-dev python3-venv
cd ~
git clone https://github.com/kedar-chintalapati/python-wrapper-st.git
cd python-wrapper-st
make release                              # builds ./lost
python3 -m venv .venv                     # a Python environment for this repo
source .venv/bin/activate
python -m pip install -e '.[images]'      # installs lost_api, plus numpy and Pillow
```

`[images]` is optional. Without it the API still works and images come back as `GrayImage` objects
instead of numpy arrays.

If the install fails with `externally-managed-environment`, pip ran outside the venv. Check that
`which python` prints a path ending in `python-wrapper-st/.venv/bin/python`. If it doesn't, run
`source .venv/bin/activate`. If the venv itself is broken, delete it with `rm -rf .venv` and repeat
the last three commands.

With a source install, rerun `make release` after changing C++ code in `src/`. Python changes take
effect immediately.

## Writing and running a script

1. Save your script anywhere, for example `~/star-tests/run.py`. It does not need to be inside this
   repo. Once installed, `lost_api` is importable from anywhere and finds `lost` by itself.
2. Open a terminal and activate the environment you installed into (once per terminal), for example:
   ```bash
   source ~/lost-env/bin/activate
   ```
3. Run it:
   ```bash
   python ~/star-tests/run.py
   ```

Relative `output_dir` paths are relative to the folder you run the script from. Results without an
`output_dir` go to a temporary folder that is deleted when the `with LostRunner()` block ends.

If you skipped `pip install`, run scripts with `PYTHONPATH=~/python-wrapper-st/python python3 run.py`
instead. If `./lost` lives somewhere else, set `LOST_BINARY=/path/to/lost` and
`LOST_BSC_PATH=/path/to/bright-star-catalog.tsv`.

## Quick start: all three layers

This is [python/examples/layers.py](python/examples/layers.py).

```python
from lost_api import pipeline, raw, tasks

# Layer 3, tasks: simulate an image, solve it, and check the answer.
shot = tasks.simulate(read_noise_stddev=0.05, seed=3)
print(shot)
fix = shot.solve()
print(fix)

# The same image as a file, solved with another method.
print(tasks.solve(shot.path, method="tetra"))

# Compare methods and noise levels over 20 random attitudes each.
print(tasks.evaluate(images=20, methods=["pyramid", "tetra"],
                     vary={"read_noise_stddev": [0.05, 0.15]}))

# Layer 2, pipeline: take over one step (the centroid algorithm) on the same shot.
with pipeline.LostRunner() as lost:
    result = lost.identify(shot, centroid=pipeline.CentroidConfig(algorithm="iwcog"))
    print("iwcog:", result.attitude, "|", lost.check_attitude(result))
    print("back up to tasks:", tasks.solve(result))

# Layer 1, raw: the exact command behind any result, and any command of your own.
print(" ".join(fix.result.args[:8]), "...")
print(raw.run("pipeline --generate 1 --print-expected-attitude -").stdout)
```

Output on Linux (shortened):

```
Shot of 155 stars at RA 88.000, DE 7.000, roll 0.000 deg
RA 87.999, DE 6.999, roll 0.007 deg, 5 stars identified, trusted: 5 of the 5 brightest expected stars seen, 0.0074 deg from the truth
RA 87.999, DE 7.000, roll 359.992 deg, 4 stars identified, trusted: 5 of the 5 brightest expected stars seen
method   read_noise_stddev  images  correct  wrong  no_answer  failed  wrong_but_trusted  correct_but_untrusted  mean_error_deg
pyramid  0.05               20      20       0      0          0       0                  0                      0.007532
pyramid  0.15               20      3        12     5          0       0                  0                      0.01624
tetra    0.05               20      20       0      0          0       0                  0                      0.00924
tetra    0.15               20      9        10     1          0       0                  0                      0.01422
iwcog: Attitude(ra_deg=87.99870..., de_deg=6.99960..., ...) | trusted: 5 of the 5 brightest expected stars seen
back up to tasks: RA 87.999, DE 6.999, roll 0.007 deg, 5 stars identified, trusted: 5 of the 5 brightest expected stars seen
pipeline --generate 1 --generate-x-resolution 1024 --generate-y-resolution 1024 --generate-centroids-only=false ...
expected_attitude_known 1
expected_attitude_ra 88
...
```

In the table, `wrong` counts answers more than 1 degree off. `wrong_but_trusted` is 0: the trust check
flagged every one of them (see the [known issue](#known-issue-confident-wrong-answers)).

## Pipeline example

This is [python/examples/example.py](python/examples/example.py). Run it with
`python python/examples/example.py`.

```python
from dataclasses import replace

from lost_api import (AttitudeConfig, Camera, CentroidConfig, GenerationConfig, LostRunner,
                      StarIdConfig)

camera = Camera.from_fov(20)
scene = GenerationConfig(x_resolution=512, y_resolution=512, ra_deg=88, de_deg=7, roll_deg=0,
                         false_stars=20, seed=7)
stages = dict(centroid=CentroidConfig(), star_id=StarIdConfig(), attitude=AttitudeConfig())

with LostRunner() as lost:
    # 1. Generate an image and read its ground truth.
    truth = lost.generate(scene, camera, output_dir="example-output", plots=True)
    print("image:", truth.image_path)
    print("true attitude:", truth.expected_attitude)
    print("stars in frame:", len(truth.expected_centroids))

    # 2. Run the star tracker on the same scene and score it against the truth.
    result = lost.run_generated(scene, camera, **stages)
    print("centroids found:", len(result.actual_centroids))
    print("stars identified:", len(result.identified_stars),
          f"({result.star_id_comparison.num_incorrect} of them wrong)")
    print("estimated attitude:", result.attitude)
    print("attitude error (deg):", result.attitude_error_deg)

    # 3. Treat the generated PNG as a real photo.
    photo = lost.identify(truth.image_path, camera)
    print("attitude from the PNG:", photo.attitude)

    # 4. Sweep read noise, one image per setting, three at a time.
    noise_levels = [0.0, 0.1, 0.2]
    runs = lost.run_generated_many([replace(scene, read_noise_stddev=n) for n in noise_levels],
                                   camera, max_workers=3, **stages)
    # Generated images know the truth, so wrong identifications can be counted.
    for noise, run in zip(noise_levels, runs):
        wrong = run.star_id_comparison.num_incorrect
        print(f"noise {noise}: {len(run.identified_stars)} stars identified ({wrong} wrong), "
              f"attitude error {run.attitude_error_deg} deg")
```

Output on Linux (shortened):

```
image: /home/you/example-output/raw_input.png
true attitude: Attitude(ra_deg=88.0, de_deg=7.0, roll_deg=0.0, quaternion=(...))
stars in frame: 155
centroids found: 5
stars identified: 4 (0 of them wrong)
estimated attitude: Attitude(ra_deg=88.00118, de_deg=7.00102, roll_deg=0.00110, quaternion=(...))
attitude error (deg): 0.0018
attitude from the PNG: Attitude(ra_deg=88.00120, de_deg=7.00100, roll_deg=0.00126, quaternion=(...))
noise 0.0: 32 stars identified (0 wrong), attitude error 0.0396 deg
noise 0.1: 4 stars identified (0 wrong), attitude error 0.0652 deg
noise 0.2: 4 stars identified (4 wrong), attitude error 138.9 deg
```

The last line is the [known issue](#known-issue-confident-wrong-answers): at high noise, star
identification can match the wrong stars, and the `(4 wrong)` count shows it. Numbers differ slightly
on macOS, whose C++ standard library draws different random noise from the same seed.

What happens:

1. `generate` renders one image. `example-output/` gets `raw_input.png`, annotated `input.png` and
   `expected.png`, and LOST's text files with the true centroids and attitude.
2. `run_generated` renders the same scene (same seed) and runs all three stages on it. Because LOST
   knows the truth for generated images, the result includes the error.
3. `identify` runs the stages on a PNG file, the same as it would for a real camera image.
4. `run_generated_many` runs one image per config, in parallel. `replace` copies a config with one
   field changed.

## Reference

### Tasks layer (`lost_api.tasks`)

| Function | What it does | Returns |
|---|---|---|
| `simulate(camera=None, attitude=None, *, generation=None, runner=None, **options)` | Renders a synthetic image and records its truth. `attitude` is `(ra, de)`, `(ra, de, roll)` in degrees, an `Attitude`, `"random"`, or `None` for LOST's default (Orion). `options` are any `GenerationConfig` fields, such as `read_noise_stddev`, `seed` or `x_resolution`. | `Shot` |
| `solve(image, camera=None, *, method="pyramid", centroid=None, star_id=None, attitude=None, check=True, runner=None)` | Finds the attitude and checks it. `method` is `"pyramid"`, `"tetra"` or `"geometric-voting"`. A database suited to the camera is built and cached. Without `camera`, an image result's own camera is used, else a 20 degree field of view. Pass stage configs to override any stage. | `Solution` |
| `evaluate(camera=None, *, methods="pyramid", images=20, vary=None, generation=None, first_seed=1, workers=None, runner=None, **options)` | Simulates and solves `images` images for each method and each combination of `vary` values, for example `vary={"read_noise_stddev": [0, 0.1]}`. Images use random attitudes and `exposure=1.0` unless you set otherwise; at LOST's default exposure most random fields are too dim to solve. `workers` runs that many at once (default: one per CPU). | `Evaluation` |
| `default_runner()` | The `LostRunner` task functions use when not given `runner=`. Its files are deleted when Python exits. | `LostRunner` |

`Shot`: `path` (the PNG), `truth` (true `Attitude`), `stars` (true star positions with catalog IDs),
`camera`, `load_image()`, `save(path)` (copy the PNG somewhere permanent), `solve(method, ...)`, and
`result` (the pipeline `PipelineResult`).

`Solution`:

| Field | Meaning |
|---|---|
| `attitude` | The `Attitude` found, or `None`. |
| `found` | Whether an attitude was found. |
| `trusted` | Whether the attitude passed the check: at least 3 of the 5 brightest catalog stars it puts in view were detected. `False` when nothing was found, `None` with `check=False`. |
| `check` | The `AttitudeCheck` details: `predicted` stars with `x`, `y`, `magnitude` and `seen`. |
| `stars` | The identified stars, with catalog IDs. |
| `error_deg`, `correct`, `wrong_ids` | Simulated images only: error from the truth, whether it is within 1 degree, and how many stars got the wrong ID. |
| `result` | The pipeline `PipelineResult`. |

`Evaluation`: `print()` it for a table. `records()` gives a list of dicts (`pd.DataFrame(ev.records())`),
and `rows` gives each `EvaluationRow` with the counts as properties and every `Solution` in
`solutions`.

### Pipeline layer (`lost_api.pipeline`, or `lost_api`)

All config objects are immutable and check their values when created, raising `LostConfigError` for
bad values. Use `dataclasses.replace(config, field=value)` to make variants.

### LostRunner

```python
LostRunner(binary=None, *, repo_root=None, catalog_path=None, auto_build=True, work_dir=None,
           cache_dir=None, timeout=None, default_database=None)
```

| Parameter | Meaning |
|---|---|
| `binary` | Path to `lost`. Default: `$LOST_BINARY`, else `./lost` in this repo, else `lost` on `PATH`. |
| `repo_root` | LOST checkout to build in. Default: `$LOST_REPO_ROOT`, else this repo. |
| `catalog_path` | Star catalog. Default: `$LOST_BSC_PATH`, else `bright-star-catalog.tsv` in the repo. |
| `auto_build` | Run `make release` if `./lost` is missing. |
| `work_dir` | Where results without an `output_dir` go. Default: a temporary folder. |
| `cache_dir` | Where built databases are cached. Default: `~/.cache/lost_api`. |
| `timeout` | Seconds before a LOST run is stopped. Default: no limit. |
| `default_database` | `DatabaseConfig` used when `StarIdConfig(database=None)`. |

Use it as `with LostRunner() as lost:`. Leaving the block calls `lost.close()`, which deletes the
temporary `work_dir`. Folders you passed as `output_dir` are kept.

Every method below except the two database methods also takes:

| Parameter | Meaning |
|---|---|
| `output_dir` | Folder for this run's files. Default: a new folder inside `work_dir`. |
| `plots` | Also save annotated PNGs (listed in `result.plots`). Not available for batches. |
| `timeout` | Overrides the runner's timeout for this call. |

#### Methods

| Method | What it does | Returns |
|---|---|---|
| `generate(generation=None, camera=None)` | Renders one image and reports its truth. | `PipelineResult` |
| `run_generated(generation=None, camera=None, *, centroid=None, star_id=None, attitude=None, comparison=None)` | Renders one image and runs the stages you pass, scored against the truth. | `PipelineResult` |
| `run_image(image, camera=None, *, centroid=None, star_id=None, attitude=None)` | Runs the stages you pass on a real image. `centroid` is required. | `PipelineResult` |
| `identify(image, camera=None, *, centroid=None, star_id=None, attitude=None)` | `run_image` with all three stages. Stages you leave out use their default config. | `PipelineResult` |
| `run_generated_many(generations, camera=None, *, centroid=None, star_id=None, attitude=None, comparison=None, max_workers=1, return_exceptions=False)` | `run_generated` for each config in the list. `max_workers` runs that many at once (`None` means one per CPU). With `return_exceptions=True` a failed image gives its error in the list instead of stopping. Each image gets its own subfolder of `output_dir`. | list of `PipelineResult` |
| `run_generated_batch(num_images, generation=None, camera=None, *, centroid=None, star_id=None, attitude=None, comparison=None)` | Renders `num_images` images in one LOST run. Faster, but only summary scores come back. Set `random_attitudes=True` to vary the attitude. | `BatchResult` |
| `database(config=None)` | Builds a star-ID database, or reuses the cached one. | `DatabaseResult` |
| `build_database(config=None, output_path=None)` | Builds a database at `output_path` (or cached, if no path). | `DatabaseResult` |
| `check_attitude(result, *, brightest=5, radius_px=4.0, min_seen=3)` | Checks `result.attitude` against the sky: of the `brightest` catalog stars it puts in view, were at least `min_seen` detected within `radius_px`? `None` if there is no attitude. | `AttitudeCheck` |

`image` can be a PNG path, a `GrayImage`, a 2-D `uint8` numpy array, or a result that carries an
image (`PipelineResult`, `Shot`, `Solution`). With a result and no `camera`, the result's camera is
used.

Stages left as `None` are skipped. On generated images you can start partway through:

- `star_id` without `centroid` identifies the generated centroids directly. With
  `GenerationConfig(centroids_only=True)` no pixels are rendered, which is the fast way to test star
  identification alone.
- `attitude` without `star_id` or `centroid` uses the true star identities.

### Camera

Set either `fov_deg`, or both `focal_length_mm` and `pixel_size_um`. With nothing set, the field of
view is 20 degrees.

| Field | Meaning |
|---|---|
| `fov_deg` | Horizontal field of view, in degrees. |
| `focal_length_mm` | Lens focal length, in mm. |
| `pixel_size_um` | Pixel side length, in micrometers. |

Shortcuts: `Camera.from_fov(20)` and `Camera.from_optics(focal_length_mm, pixel_size_um)`.

### GenerationConfig

Settings for generated images. Defaults are LOST's defaults. Magnitudes are astronomical: smaller is
brighter.

| Field | Default | Meaning |
|---|---|---|
| `x_resolution`, `y_resolution` | 1024, 1024 | Image size in pixels. |
| `ra_deg`, `de_deg`, `roll_deg` | 88, 7, 0 | Camera attitude: right ascension, declination, roll. |
| `random_attitudes` | False | Use a random attitude (chosen from `seed`) instead. |
| `seed` | 394859 | Random seed for noise and random attitudes. Seeds 0 and 1 give the same image. |
| `time_based_seed` | False | Use the clock as the seed. |
| `zero_mag_photons` | 20000 | Photons per time unit from a magnitude 0 star. Raise it for brighter stars. |
| `saturation_photons` | 150 | Photons at which a pixel is fully white. |
| `exposure` | 0.2 | Exposure time. Affects brightness and motion blur. |
| `spread_stddev` | 1.0 | Star blur radius (Gaussian standard deviation, pixels). |
| `oversampling` | 4 | Samples per pixel (antialiasing). Must be a perfect square. |
| `shot_noise` | True | Simulate photon shot noise. |
| `dark_current` | 0.1 | Dark current brightness, 0 (none) to 1 (white). |
| `read_noise_stddev` | 0.05 | Read noise, as a fraction of full brightness. |
| `blur_ra_deg`, `blur_de_deg`, `blur_roll_deg` | 0, 0, 0 | Motion blur direction. |
| `readout_time` | 0 | Rolling shutter readout time. 0 turns it off. |
| `false_stars` | 0 | Number of fake stars placed randomly on the sky. |
| `false_min_mag`, `false_max_mag` | 8.0, 1.0 | Dimmest and brightest fake star magnitude. |
| `cutoff_mag` | 6.0 | Magnitude with a 50% chance of being included in the input centroids. 100 includes all. |
| `perturb_centroids_stddev` | 0 | Random error added to the input centroids, in pixels. |
| `centroids_only` | False | Produce centroids but no image. |
| `interesting_threshold` | None (0.05) | Photon level below which a star's faint edge is not drawn. Lower is more accurate for very bright stars, but slower. |
| `extra_options` | {} | Extra `lost` flags passed through as-is, for LOST forks, e.g. `{"generate-obstruct": 2}`. |

At the default brightness only the brightest few stars are detectable in most random fields. Raise
`zero_mag_photons` or `exposure` for more.

### Stage configs

| Class | Field | Default | Meaning |
|---|---|---|---|
| `CentroidConfig` | `algorithm` | `"cog"` | `"cog"` (center of gravity), `"iwcog"` (iterative weighted), `"dummy"` (random, for testing). |
| | `magnitude_filter` | None | Drop centroids whose LOST brightness value (higher is brighter) is below this. |
| | `brightest_only` | None | Keep only this many of the brightest centroids. |
| | `dummy_stars` | None (5) | Number of centroids the `dummy` algorithm makes. |
| `StarIdConfig` | `algorithm` | `"py"` | `"py"` (pyramid), `"tetra"` (Tetra), `"gv"` (geometric voting), `"dummy"`. |
| | `database` | None | A `.dat` path, a `DatabaseConfig`, or `None` for the runner's default. Configs are built once and cached. |
| | `angular_tolerance_deg` | 0.04 | Expected centroid error, in degrees. |
| | `false_stars_estimate` | 500 | Expected number of false stars. |
| | `max_mismatch_probability` | 0.001 | Highest allowed chance of a wrong identification. |
| | `tetra_pairing` | None (`"triad"`) | Tetra only: `"triad"` or `"centroid-radius"`. |
| | `tetra_pattern_search_range` | None (0.001) | Tetra only: how far around a pattern's key to search. |
| | `tetra_pattern_match_tolerance` | None (0.001) | Tetra only: how closely a pattern must match. |
| `AttitudeConfig` | `algorithm` | `"dqm"` | `"dqm"` (Davenport Q), `"triad"`, `"quest"`. |
| `ComparisonConfig` | `centroid_threshold_px` | 2.0 | A found centroid this close to a true one counts as correct. |
| | `attitude_threshold_deg` | 1.0 | An attitude this close to the truth counts as correct. |

### DatabaseConfig

The star identification database. It has a kvector section (used by `"py"` and `"gv"`), a Tetra
section (used by `"tetra"`), or both. Defaults follow LOST's README: kvector only.

| Field | Default | Meaning |
|---|---|---|
| `max_stars` | 5000 | Keep this many of the brightest catalog stars. |
| `min_mag` | None | Drop stars dimmer than this magnitude. None keeps all. |
| `min_separation_deg` | 0.08 | Drop stars closer than this to another star. |
| `kvector` | True | Include the kvector section. |
| `kvector_min_distance_deg` | 0.2 | Smallest star pair distance stored. |
| `kvector_max_distance_deg` | 15.0 | Largest star pair distance stored. Keep it near your field of view. |
| `kvector_distance_bins` | 10000 | Number of distance bins. |
| `tetra` | False | Include the Tetra section (adds about 30 MB and a few seconds to build). |
| `tetra_max_fov_deg` | 12.0 | Widest field of view Tetra patterns cover. Must be at least your camera's. |
| `tetra_edge_ratio_bins` | 50 | Number of bins for pattern edge ratios. |
| `tetra_pattern_stars_per_fov` | 10 | Stars per field of view used to build patterns. |
| `swap_integer_endianness`, `swap_decimal_endianness` | False | Write the database for a machine with the other byte order. |

`DatabaseConfig.for_camera(camera, (width, height), algorithm="py")` returns a database suited to a
camera. For `"py"` and `"gv"` it is the default, with `kvector_max_distance_deg` widened to the
diagonal field of view when the default is too small. For `"tetra"` it is a Tetra-only database
over 10000 stars with `tetra_max_fov_deg` at 1.25 times the horizontal field of view.

Tetra works best with the full catalog and bright images. LOST's own test uses
`DatabaseConfig(max_stars=10000, kvector=False, tetra=True, tetra_max_fov_deg=25)`,
`GenerationConfig(exposure=1.0)` and `CentroidConfig(magnitude_filter=3)`.

### Known issue: confident wrong answers

On noisy images, star identification sometimes reports stars as identified when every match is
wrong, giving an attitude tens of degrees off. Upstream LOST behaves the same way, so the cause is in
LOST, not this package. On generated images, `star_id_comparison.num_incorrect` and
`Centroid.correctly_identified` show when it happens.

For any image, `Solution.trusted` (or `LostRunner.check_attitude`) catches it. A correct attitude
predicts where the brightest stars should be, and they are there. A wrong one predicts stars that are
not. `tasks.evaluate(images=100, methods=["pyramid", "tetra"], vary={"read_noise_stddev": [0.05,
0.1, 0.15]})`, 600 images in all, gave:

| Read noise | Pyramid wrong | Tetra wrong |
|---|---|---|
| 0.05 | 0 of 100 | 0 of 100 |
| 0.10 | 24 of 100 | 1 of 100 |
| 0.15 | 75 of 100 | 55 of 100 |

The check flagged all 155 wrong answers (each saw at most 2 of the 5 brightest predicted stars). It
also rejected 2 of the 374 correct ones. Treat untrusted answers as no answer.

### Results

`PipelineResult` (one image):

| Field | Meaning |
|---|---|
| `attitude` | Estimated `Attitude`, or `None` if it was not found. |
| `expected_attitude` | True `Attitude` (generated images). |
| `attitude_error_deg` | Angle between the two, in degrees. |
| `actual_centroids` | Centroids the pipeline found, as `Centroid` objects. |
| `identified_stars` | The actual centroids that were matched to a catalog star. |
| `input_centroids` | Generated centroids given to star ID (generated images). |
| `expected_centroids` | Every catalog star in the frame (generated images). |
| `centroid_comparison` | `num_correct`, `num_extra`, `mean_error_px`. |
| `star_id_comparison` | `num_correct`, `num_incorrect`, `num_total`, `num_images_correct`, `num_images_incorrect`. |
| `attitude_comparison` | `mean_error_deg`, `availability` (fraction correct), `error_rate` (fraction wrong). |
| `timing` | Per stage (`"centroiding"`, `"starid"`, `"attitude"`, `"total"`): `average_ns`, `min_ns`, `max_ns`, `p95_ns`, `average_ms`. |
| `image_path` | The generated PNG, or the input image. |
| `plots` | Annotated PNGs by name, when `plots=True`. |
| `output_dir` | Folder with LOST's raw output files. |
| `metrics` | Every raw value LOST printed. |
| `command_line` | The `lost` command that ran. Paste it in a terminal to rerun. |
| `args` | The same command as a tuple without the program, for `raw.run(result.args)`. |
| `camera`, `generation`, `stages` | What produced the result: its `Camera`, its `GenerationConfig` (generated images), and the stage configs by name. |
| `resolution` | Image size `(width, height)`, when known. |
| `load_image()` | The image as a numpy array (or a `GrayImage` without numpy). |
| `load_gray_image()` | The image as a `GrayImage`. |

`BatchResult` (from `run_generated_batch`) has `num_images`, `centroid_comparison`,
`star_id_comparison`, `attitude_comparison`, `timing`, `metrics`, and the average centroid counts
`mean_num_expected_centroids`, `mean_num_input_centroids`, `mean_num_actual_centroids`.

`Centroid`: `x`, `y` (pixels from the top left), `catalog_id` (catalog star number, or `None`),
`expected_catalog_ids` (correct matches, generated images), `correctly_identified`.

`Attitude`: `ra_deg`, `de_deg`, `roll_deg`, `quaternion` as `(real, i, j, k)`, and
`angle_to(other)` in degrees.

`DatabaseResult`: `path`, `config`, `cached`, `size_bytes`.

### Images

| Function | What it does |
|---|---|
| `read_png(path, lost_view=False)` | Reads a PNG as a `GrayImage`. `lost_view=True` gives exactly what LOST sees, which is about 1% darker because of LOST's gray conversion. |
| `write_png(path, image)` | Saves a `GrayImage` or 2-D `uint8` array as a PNG. |
| `GrayImage(width, height, pixels)` | An 8-bit grayscale image. `image[y, x]`, `.shape`, `.to_numpy()`, `GrayImage.from_array(array)`. |

### Errors

All errors are subclasses of `LostError`.

| Error | When |
|---|---|
| `LostConfigError` | A bad setting or stage combination. Raised before LOST runs. |
| `LostBinaryNotFoundError` | `lost` or the star catalog was not found. |
| `LostBuildError` | `make release` failed. |
| `LostExecutionError` | LOST failed. Has `command`, `returncode`, `stdout`, `stderr`, `diagnostics`, and `crashed`. |
| `LostUnsupportedOptionError` | The `lost` program does not have a flag you used. `.option` names it. |
| `LostTimeoutError` | A run went past its timeout. |

`LostWarning` is a warning (not an error) for a database that does not suit the camera's field of view.

### Raw layer (`lost_api.raw`)

| Function | What it does | Returns |
|---|---|---|
| `run(args, *, cwd=None, timeout=None, lost=None)` | Runs `lost <args>`. `args` is a list (`["pipeline", "--fov", 20]`) or one string split like a shell command. Relative output paths land in `cwd` (default: the current folder). A failure raises `LostExecutionError`, the same as the other layers. | `RawRun` |
| `help(command="pipeline")` | LOST's own manual for `pipeline` or `database`. | `str` |
| `read_output(path)` | Parses a `key value` file LOST wrote (`--print-*`, `--compare-*`). | `dict` |
| `binary()` | The `LostBinary` this layer runs. | `LostBinary` |

`RawRun`: `stdout`, `stderr`, `command`, `args`, `cwd`, `command_line`.

## Changes to LOST

This repo is [LOST](https://github.com/UWCubeSat/lost) (the `upstream` remote, merged up to its
November 19, 2026 master) plus the `python/` folder and a few small C++ changes the API relies on.
Use the `lost` built here, not a stock LOST build.

- Text outputs print full precision instead of 6 digits.
- `--print-actual-centroids` writes each centroid's expected ID to its file instead of the terminal.
- `--print-actual-centroids` also works when star ID runs on generated centroids.
- New option `--generate-interesting-threshold` (in `src/main.cpp`).
- Builds on Windows with MinGW: binary outputs are written in binary mode, and
  `src/portability.hpp` supplies `rand_r`.

To pull in newer upstream changes: `git fetch upstream`, `git merge upstream/master`, rebuild, and run
the tests. The option drift test fails if upstream adds, renames or re-defaults an option the API
does not map yet.

## Tests

```bash
python -m unittest discover -s python/tests -t python/tests
```

The tests use whichever `lost_api` is installed, so they also check an installed wheel.

## Building wheels

From a source install, with the venv active:

```bash
python -m pip install build patchelf auditwheel cibuildwheel
```

| Goal | Command | Output |
|---|---|---|
| Linux wheel (needs Docker) | `cibuildwheel --platform linux --output-dir wheelhouse` | `wheelhouse/*manylinux_2_28*.whl` |
| Windows wheel (needs Docker, runs on Linux or WSL) | `bash packaging/build-windows-wheel.sh` | `wheelhouse/*win_amd64.whl` |
| macOS wheel (on a Mac) | `bash packaging/macos-build-and-test.sh` | `wheelhouse/*macosx*.whl` and a test report |
| Source package (compiles LOST when installed) | `python -m build --sdist` | `dist/*.tar.gz` |
| All of the above | Run the "Build wheels" workflow from the GitHub Actions tab | downloadable artifacts |

Each wheel contains a compiled `lost` and every library it needs, so the target machine needs no
compiler or cairo. Send the `.whl` file to someone and they follow Option 1. To publish later,
upload the same files with `twine upload`.

To make a release: bump `__version__` in `python/lost_api/__init__.py`, build the files above, run
`gh release create vX.Y.Z wheelhouse/*.whl dist/*.tar.gz`, and update the version in the links and
commands under Option 1.

To have a Mac user build and test the macOS wheel, send them the source package (`dist/*.tar.gz`) and
[packaging/MAC-TESTING.md](packaging/MAC-TESTING.md).
