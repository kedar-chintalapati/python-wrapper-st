# LOST Python API

`lost_api` is a Python interface to [LOST](https://github.com/UWCubeSat/lost), the University of
Washington Husky Satellite Lab's open-source star tracker. A star tracker uses a photo of the sky
to work out how a camera is oriented. LOST is a C++ command-line program called `lost`. The Python
package starts it as a separate process and reads its output files into Python objects.

LOST finds bright spots, matches their pattern to known stars, and calculates the camera's
orientation. It can also generate test images with known answers so you can measure how well
the tracker works.

### Key terms

| Term | Meaning |
|---|---|
| Centroid | The estimated center of a bright spot. LOST reports `x` to the right and `y` down, in pixels from the upper-left corner. The first pixel's center is at `(0.5, 0.5)`. |
| Catalog | A list of known stars, with their positions in the sky, brightnesses, and IDs. LOST uses the Yale Bright Star Catalog. A catalog ID is the star's number in that list. |
| Magnitude | A measure of a star's apparent brightness. Lower numbers mean brighter stars. |
| Star identification (star ID) | Matching the spots in the image to catalog stars. Pyramid, Tetra, and geometric voting are three methods for doing this. |
| Attitude | The camera's orientation, including where it points and how it is turned. Right ascension (RA) is like longitude on the sky. Declination (DE) is the angle north or south of the sky's equator. Roll is the rotation about the camera's pointing direction. LOST reports all three in degrees. |
| Field of view (FOV) | The angle a camera sees across an image. In `Camera`, the FOV setting is the angle across the image's width. |
| Database | A file made from the catalog, with star patterns or pair distances calculated in advance so the matching method can look them up quickly. |

## Install

Use Python 3.10 or newer.

### Option 1. Install a prebuilt wheel

[Version 0.5.0](https://github.com/kedar-chintalapati/python-wrapper-st/releases/tag/v0.5.0)
is available in the wheels below. A wheel is one `.whl` file containing the API, a compiled
`lost`, and everything LOST needs. Nothing has to be compiled.

| Platform | Wheel |
|---|---|
| Linux or WSL on Intel/AMD, with glibc 2.28+ (Ubuntu 20.04+, Debian 11+, RHEL 8+) | [lost_python_api-0.5.0-py3-none-manylinux_2_28_x86_64.whl](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.5.0/lost_python_api-0.5.0-py3-none-manylinux_2_28_x86_64.whl) |
| Windows on Intel/AMD | [lost_python_api-0.5.0-py3-none-win_amd64.whl](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.5.0/lost_python_api-0.5.0-py3-none-win_amd64.whl) |

Create a virtual environment, an isolated Python installation for this package. On Linux or WSL
(Windows Subsystem for Linux), activate it and install directly from the wheel URL.

```bash
python3 -m venv ~/lost-env
source ~/lost-env/bin/activate
python -m pip install "lost-python-api[images] @ https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.5.0/lost_python_api-0.5.0-py3-none-manylinux_2_28_x86_64.whl"
python -m lost_api
```

On Windows PowerShell, use the environment's Python executable directly.

```powershell
py -m venv $HOME\lost-env
& $HOME\lost-env\Scripts\python.exe -m pip install "lost-python-api[images] @ https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.5.0/lost_python_api-0.5.0-py3-none-win_amd64.whl"
& $HOME\lost-env\Scripts\python.exe -m lost_api
```

The optional `[images]` adds NumPy and Pillow. The install check, `python -m lost_api`, prints
the package version and the paths to `lost` and the star catalog. The last line starts with
`self-test passed` on success.

There is no 0.5.0 wheel for macOS or Linux on ARM yet. Use [Option 2](#option-2-install-from-source)
on those platforms. On Apple Silicon with macOS 15 or newer, you can also use the older
[v0.3.1 Apple Silicon wheel](https://github.com/kedar-chintalapati/python-wrapper-st/releases/download/v0.3.1/lost_python_api-0.3.1-py3-none-macosx_15_0_arm64.whl)
as the URL in the Linux install command. That version has only the [pipeline layer](#pipeline-layer).

### Option 2. Install from source

Build from source to change LOST or the API, or to use a platform without a wheel.
On Windows, use WSL. In WSL, clone into the Linux home folder (`~`).
Creating a virtual environment on a Windows drive under `/mnt/c` can be very slow.
On macOS, see the [Homebrew dependencies and Mac build instructions](packaging/MAC-TESTING.md).
On Linux or WSL, run the following.

```bash
sudo apt install g++ make groff xxd libcairo2-dev libeigen3-dev python3-venv
cd ~
git clone https://github.com/kedar-chintalapati/python-wrapper-st.git
cd python-wrapper-st
make release                              # compiles LOST into ./lost (a few minutes)
python3 -m venv .venv                     # a Python environment for this repo
source .venv/bin/activate
python -m pip install -e '.[images]'      # installs lost_api, plus numpy and Pillow
python -m lost_api                        # checks the install: ends with "self-test passed"
```

After changing C++ code in `src/`, run `make release` again. The `-e` install uses the Python
files directly from the checkout, so Python edits take effect the next time you run a script.
If pip reports `externally-managed-environment`, run `source .venv/bin/activate` and try again.
To recreate a broken source environment, run `rm -rf .venv` from the checkout and repeat the last
four install commands.

## Your first script

Use the `tasks` module to make a test image and solve it. `tasks.simulate()` returns a `Shot`,
which holds a generated PNG and the known attitude used to make it. Read noise is random variation
in pixel brightness that mimics sensor readout. Here `read_noise_stddev=0.05` sets the typical
variation (standard deviation) to 5% of the full black-to-white range. A seed is the integer starting
point for the random generator. Reuse it with the same settings and LOST build for a repeatable test.

Save this as `first.py`.

```python
from lost_api import tasks

shot = tasks.simulate(read_noise_stddev=0.05, seed=3)
print(shot)

solution = shot.solve()
print(solution.attitude)
print(solution.passed_check)
print(solution.error_deg)
```

Run `python first.py` in the active environment. With the Windows wheel setup above, run
`& $HOME\lost-env\Scripts\python.exe first.py`.

Example output from a run with the default simulated view near Orion.

```
Shot of 155 stars at RA 88.000, DE 7.000, roll 0.000 deg
Attitude(ra_deg=87.99856..., de_deg=6.99936..., roll_deg=0.00707..., quaternion=(...))
True
0.0074...
```

`shot.solve()` returns a `Solution`. Its `attitude` is an `Attitude` object. It gives RA, DE,
and roll in degrees and a *quaternion*, a four-number rotation in `(real, i, j, k)` order.
`error_deg` is the smallest rotation from the answer to the known attitude, in degrees.
`passed_check` tells you whether enough bright stars appeared near the positions predicted by the
answer. The check also works on real images. See [the measured results](#known-issue-confident-wrong-answers).

### Camera

A `Camera` tells LOST how much sky each pixel covers. Import it with `from lost_api import Camera`.
Choose one of these forms for the image you will actually solve.

- `Camera.from_fov(20)` or `Camera(fov_deg=20)` sets `fov_deg`, the horizontal field of view,
  to 20 degrees.
  Look up or measure the horizontal angle for the lens and image mode in use. A diagonal FOV spec
  gives a different angle. Match the field of view to the image's crop.
- `Camera.from_optics(focal_length_mm=12, pixel_size_um=3.45)` uses the lens focal length
  `focal_length_mm` in millimeters and the sensor pixel pitch `pixel_size_um` in micrometers.
  Use the actual focal length for your lens or zoom setting. Look up the pixel pitch (the distance
  between neighboring pixel centers) in the sensor specs. Use the effective pitch if the camera
  combines or resamples pixels. LOST derives the FOV from these values and the image width.

The numbers are examples. Use your own camera's values. A wrong value gives LOST the wrong angles
between detected stars, which can lead to no answer or a wrong attitude. FOV must be positive and
at most 179.999 degrees. Both optics values must be positive if you choose that form. `Camera()`
uses LOST's 20-degree horizontal default. The same default applies if you omit the camera when
simulating. For `tasks.solve()` with a bare file or pixel array, supply a `Camera` explicitly.

```python
from lost_api import Camera, tasks

camera = Camera.from_fov(20)  # Use the horizontal field of view of your image.
solution = tasks.solve("photo.png", camera)
if solution.passed_check:
    print(solution.attitude)
```

A plain PNG has no known attitude in this API, so `solution.error_deg` is `None`.
You can keep a generated image with `shot.save("my.png")`.

## Which layer to use

| Layer | Use it for | Import |
|---|---|---|
| 3. [Tasks](#tasks-layer) | Generate a test image, solve an image, or compare methods with settings chosen for you. | `from lost_api import tasks` |
| 2. [Pipeline](#pipeline-layer) | Choose each stage, meaning one step of the tracker, and set its options. `LostRunner` runs LOST and returns the parsed results. | `from lost_api import pipeline` or `from lost_api import LostRunner` |
| 1. [Raw](#raw-layer) | Supply the arguments to `lost` yourself and get its text output. | `from lost_api import raw` |

## Writing and running a script

Save your script anywhere. An installed package can locate LOST and the catalog from outside the
source checkout. Activate the environment in each Bash terminal with `source ~/lost-env/bin/activate`
for a wheel or `source .venv/bin/activate` from the source checkout. Run `python path/to/script.py`.
For the Windows wheel, use `& $HOME\lost-env\Scripts\python.exe path\to\script.py`.

To run from a source checkout without installing the Python package, use
`PYTHONPATH=~/python-wrapper-st/python python3 run.py` on Linux or WSL. If you keep the program and
catalog elsewhere, set the `LOST_BINARY` and `LOST_BSC_PATH` environment variables to their paths.

Relative file and output folder paths start from the current directory of your terminal.
By default, task files stay in a temporary folder until Python exits. Pipeline files in the default work folder stay
until the [runner](#lostrunner) closes. Pass `output_dir` to a pipeline
run to keep its files, or use `Shot.save(path)` to keep a task's PNG.

## Quick start with all three layers

Run [python/examples/layers.py](python/examples/layers.py) with
`python python/examples/layers.py` from the checkout.

- `tasks.evaluate()` runs a simulated test for each method and setting. Here it compares Pyramid
  and Tetra on 20 views per read-noise setting and prints an [Evaluation table](#evaluate).
- `pipeline.LostRunner()` makes an object that runs LOST. In a `with` block it cleans up its
  temporary files on exit. `identify()` runs all three tracker stages and returns a [PipelineResult](#results).
  Here `CentroidConfig(algorithm="iwcog")` selects a method that repeatedly refines the
  brightness-weighted center of each spot. `lost.check_attitude(result)` returns the
  [sky check](#checking-an-attitude), which the example attaches with `tasks.Solution(result, check)`.
- A `Shot` or `Solution` keeps its pipeline result in `.result`. The pipeline result keeps the
  camera and the stage settings it used in `.camera` and `.stages`. `**result.stages` supplies those
  settings as named arguments. It also keeps the LOST arguments in `.args`.
- `raw.run()` executes the saved arguments in the same output folder with the same executable.
  `raw.read_output()` reads one of the text files as a dictionary. A final raw command prints the
  known attitude of a newly generated image to standard output.

```python
from lost_api import pipeline, raw, tasks

# Layer 3, tasks: simulate an image, solve it, and check the answer.
shot = tasks.simulate(read_noise_stddev=0.05, seed=3)
print(shot)
fix = shot.solve()
print(fix)

# The same image as a plain file (which needs its camera), solved with another method.
print(tasks.solve(shot.path, shot.camera, method="tetra"))

# Compare methods and noise levels over 20 random attitudes each.
print(tasks.evaluate(images=20, methods=["pyramid", "tetra"],
                     vary={"read_noise_stddev": [0.05, 0.15]}))

with pipeline.LostRunner() as lost:
    # Layer 2, pipeline: take over one step (the centroid algorithm) on the same shot.
    result = lost.identify(shot, centroid=pipeline.CentroidConfig(algorithm="iwcog"))
    print("iwcog:", tasks.Solution(result, lost.check_attitude(result)))

    # Back up to tasks, keeping those stages: results remember them.
    print("tasks again:", tasks.solve(result, runner=lost, **result.stages))

    # Layer 1, raw: rerun that exact command and read one of its output files.
    raw.run(result.args, cwd=result.output_dir, lost=lost.binary)
    print("raw rerun RA:", raw.read_output(result.output_dir / "attitude.txt")["attitude_ra"])

# Or any command line of your own.
print(raw.run("pipeline --generate 1 --print-expected-attitude -").stdout)
```

Recorded Linux output. The last command's output is shortened.

```
Shot of 155 stars at RA 88.000, DE 7.000, roll 0.000 deg
RA 87.999, DE 6.999, roll 0.007 deg, 5 stars identified, passed check: 5 of the 5 brightest expected stars seen, 0.0074 deg from the truth
RA 87.999, DE 7.000, roll 359.992 deg, 4 stars identified, passed check: 5 of the 5 brightest expected stars seen
method   read_noise_stddev  images  correct  wrong  no_answer  unscored  failed  wrong_passed_check  correct_failed_check  mean_correct_error_deg
pyramid  0.05               20      20       0      0          0         0       0                   0                     0.007532
pyramid  0.15               20      3        12     5          0         0       0                   0                     0.01624
tetra    0.05               20      20       0      0          0         0       0                   0                     0.00924
tetra    0.15               20      9        10     1          0         0       0                   0                     0.01422
iwcog: RA 87.999, DE 7.000, roll 0.007 deg, 5 stars identified, passed check: 5 of the 5 brightest expected stars seen
tasks again: RA 87.999, DE 7.000, roll 0.007 deg, 5 stars identified, passed check: 5 of the 5 brightest expected stars seen
raw rerun RA: 87.9987075969896
expected_attitude_known 1
expected_attitude_ra 88
...
```

Passing `shot.path` gives the solver just a PNG, so the Tetra line has no measured error.
The pipeline `identify()` call also uses just the image and its camera. The check still works in both
cases because it compares the found attitude to detections in the image. In the table, `wrong`
counts answers more than 1 degree from the known attitude.

## Pipeline example

Run [python/examples/example.py](python/examples/example.py) with
`python python/examples/example.py` from the checkout.

The example makes a `GenerationConfig`, a set of instructions for simulating an image. It sets
the image size in pixels, the camera angles in degrees, and the random seed. `false_stars=20`
adds 20 artificial stars at random positions across the sky. Only those in view affect the image.
The other three configs select the settings for finding spots, matching stars, and estimating
attitude. Empty config constructors select the [stage defaults](#stage-configs).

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

Recorded Linux output, shortened.

```
stars in frame: 155
stars identified: 4 (0 of them wrong)
attitude error (deg): 0.0018
noise 0.0: 32 stars identified (0 wrong), attitude error 0.0396 deg
noise 0.1: 4 stars identified (0 wrong), attitude error 0.0652 deg
noise 0.2: 4 stars identified (4 wrong), attitude error 138.9 deg
```

`generate()` saves the raw PNG, annotated images, and text files with the known star positions and
attitude in `example-output/`. `run_generated()` generates the same image from the same settings
and scores the result against the known answer. `identify()` solves the saved PNG. For the noise
test, `dataclasses.replace()` copies the settings with a different read noise value, and
`run_generated_many()` returns the results in input order. In the last line, all four star
identifications were wrong. See the [known issue](#known-issue-confident-wrong-answers).

## Reference

### Tasks layer

Import with `from lost_api import tasks`. The tasks make images, solve them, and count outcomes.
For simulation and evaluation, an omitted `camera` uses a 20-degree horizontal field of view.
See [Camera](#camera) to supply your own. All three functions accept `runner`. You can leave it
out. `tasks.default_runner()` provides a shared [LostRunner](#lostrunner) that runs LOST and removes
its temporary files at Python exit. Pass your own to choose where files go or which program to run.

#### Simulate

```python
simulate(camera=None, attitude=None, *, generation=None, runner=None, **options) -> Shot
```

`simulate()` returns a `Shot` with one PNG and the answer used to generate it. The default image is
1024 by 1024 pixels. The default attitude is RA 88, DE 7, roll 0 degrees. Set `attitude` to
`(ra_deg, de_deg)` for zero roll, `(ra_deg, de_deg, roll_deg)`, a returned `Attitude`, or
`"random"` to pick a pointing direction and roll from the seed. `None` keeps the generation
settings. For example, `tasks.simulate(attitude=(90, 10), x_resolution=512, seed=7)`.

To change other simulation settings, pass [GenerationConfig fields](#generationconfig) as named
arguments. Read noise, seed, and image size work this way. You can also pass a reusable
`GenerationConfig(...)` as `generation`. Named options override that object, and `attitude` is
applied last. A `Shot` always needs pixels. For star positions only, see
[the pipeline stage rules](#choosing-stages).

| `Shot` member | Meaning |
|---|---|
| `path`, `save(path)` | Path of the PNG. `save` copies it and returns the new path. |
| `truth`, `stars` | Known `Attitude` and the expected image positions as [Centroid](#results) objects, with IDs for catalog stars. |
| `camera`, `load_image()` | Camera used to generate the image. `load_image()` returns a NumPy array if NumPy is installed, otherwise a [GrayImage](#images). |
| `solve(method=None, **options)` | Calls `tasks.solve()` on this shot, using the runner that made it by default. Pass any other solve options by name. |
| `runner`, `result` | Runner that made the shot and its [PipelineResult](#results). |

#### Solve

```python
solve(image, camera=None, *, method=None, centroid=None, star_id=None, attitude=None,
      check=True, runner=None) -> Solution
```

| Parameter | Meaning |
|---|---|
| `image` | A `Shot`, `Solution`, or [PipelineResult](#results) whose PNG still exists, or a PNG path or [pixel data](#images). |
| `camera` | Required for a path or pixel data. When you pass a result, its camera is used unless you give another. |
| `method` | `"pyramid"` (default), `"tetra"`, or `"geometric-voting"`. `"py"` and `"gv"` are short names for Pyramid and geometric voting. The API builds the [star pattern database](#databaseconfig) as needed and saves it for reuse. |
| `centroid`, `star_id`, `attitude` | Optional [stage configs](#stage-configs) for finding spots, matching stars, and estimating orientation. Use a `StarIdConfig` in place of `method`. An explicit database in that config is used as supplied. |
| `check` | With `True`, check that bright catalog stars predicted by the attitude appear near detected spots. With `False`, skip the check. |

The returned `Solution` exposes these fields.

| Field | Meaning |
|---|---|
| `attitude`, `found` | The estimated `Attitude` or `None`. `found` is true when an attitude was returned. |
| `passed_check`, `check` | The check looks for up to five of the brightest predicted stars away from the edges. It passes if at least three have distinct detections within four pixels. `passed_check` is `False` if there is no attitude and `None` if there is an attitude but the check was skipped. `check` holds the [AttitudeCheck details](#checking-an-attitude) when available. |
| `stars` | Detected positions identified as catalog stars, as [Centroid](#results) objects. |
| `error_deg`, `correct` | Smallest rotation from the estimate to the known attitude, in degrees. `correct` is true for errors at most 1 degree. Both are `None` if the error cannot be calculated. |
| `wrong_ids` | Number of wrong star IDs, or `None` if they were not scored. When solving a result with known truth, a match is correct if the same catalog ID is within 2 pixels of the detected position. Passing only a PNG path drops the known answer. |
| `result` | The [PipelineResult](#results) with the detailed outputs. |

Treat an attitude that fails the check as no answer. The [known issue](#known-issue-confident-wrong-answers)
shows how the check performed on simulated images.

#### Evaluate

```python
evaluate(camera=None, *, methods="pyramid", images=20, vary=None, generation=None,
         first_seed=1, workers=None, runner=None, **options) -> Evaluation
```

`evaluate()` simulates and solves `images` images for each method and each combination of the
settings in `vary`. For example, `tasks.evaluate(images=10, vary={"read_noise_stddev": [0.05, 0.15]})`
tries two noise levels with Pyramid. `images` must be a positive integer. `methods` accepts one name or an iterable
of names from [solve](#solve). Each image is scored against its known attitude and checked against
the predicted sky.

| Parameter | Meaning |
|---|---|
| `generation`, `options` | Base [simulation settings](#generationconfig). By default the attitude is random for each image and `exposure=1.0`. Exposure is how long light is collected, in simulation time units. The longer exposure makes more stars visible than the usual 0.2 default. Named options override the base settings. |
| `vary` | A dictionary from generation field names to sequences of values, such as `{"read_noise_stddev": [0.05, 0.15]}`. Each combination overrides the base settings. |
| `first_seed` | Starting seed for every row. Image `i`, counting from 0, uses `first_seed + i` so the same seed is used across rows. Any seed in the base config is replaced. Use `first_seed` instead of a `seed` option or a `vary` entry for `seed`. Keep `time_based_seed` and `centroids_only` false. The seed, clock seed, and centroids-only flags are also disallowed in [`extra_options`](#generationconfig), the pass-through command-line settings. |
| `workers` | Number of LOST processes that can run at once. `None` uses one per CPU. |

Print the returned `Evaluation` for a table. `evaluation.rows` holds one `EvaluationRow` for each
method and settings combination. Each row has `method`, `settings` (the varied values), and
`solutions` (one `Solution` or [LostError](#errors) per image, in seed order). `row.record()`
returns the settings and counts as one dictionary. `evaluation.records()` returns a list of those
dictionaries.

| Row field | Meaning |
|---|---|
| `images` | Number of attempts in this row. |
| `correct`, `wrong` | Answers within 1 degree of the known attitude, and answers farther away. |
| `no_answer`, `unscored`, `failed` | Runs with no attitude, found attitudes that could not be scored, and attempts recorded as errors. |
| `wrong_passed_check`, `correct_failed_check` | Wrong answers that passed the sky check, and correct answers it rejected. |
| `mean_correct_error_deg` | Mean error in degrees over correct answers, or `None` if there are no correct answers. |

### Pipeline layer

Use `from lost_api import pipeline`, or import the runner and config classes directly with
`from lost_api import LostRunner, GenerationConfig`. A *config* is an object that holds settings
for one part of the run. Create one with named arguments, such as `GenerationConfig(seed=7)`.
Omitted fields use the defaults below. The constructors check settings and raise
[LostConfigError](#errors) for invalid values. Use `dataclasses.replace(config, seed=8)` to make
a new generation config with a different seed.

#### LostRunner

A `LostRunner` starts `lost`, manages its files and database cache, and returns parsed results.

```python
LostRunner(binary=None, *, repo_root=None, catalog_path=None, auto_build=True, work_dir=None,
           cache_dir=None, timeout=None, default_database=None)
```

| Parameter | Meaning |
|---|---|
| `binary` | A path to the LOST program or a `LostBinary` object. A `LostBinary` represents the program and its catalog. Without an explicit path, lookup tries `LOST_BINARY`, a bundled copy if no checkout was explicitly selected, the checkout's executable, then `lost` on `PATH`. |
| `repo_root` | LOST source checkout to use. Defaults to `LOST_REPO_ROOT` or the checkout containing the Python package, if found. |
| `catalog_path` | Path to the catalog file. Lookup uses this path or `LOST_BSC_PATH` if set. Otherwise it looks for `bright-star-catalog.tsv` in the bundled or source location and beside the executable. |
| `auto_build` | Allow `make release` when a selected checkout lacks the executable. An existing `LostBinary` supplies its own program, catalog, and build settings. |
| `work_dir` | Parent folder for runs without an `output_dir`. If omitted, the runner creates a temporary folder as needed. |
| `cache_dir` | Parent folder for saved databases. Defaults to `%LOCALAPPDATA%\lost_api\cache` on Windows when `LOCALAPPDATA` is set, otherwise `$XDG_CACHE_HOME/lost_api` or `~/.cache/lost_api`. |
| `timeout` | Time limit per LOST process, in seconds. `None` gives no limit. |
| `default_database` | A [DatabaseConfig](#databaseconfig) used by `database()` and by star ID when no database is supplied. Defaults to `DatabaseConfig()`. |

Use `with LostRunner() as runner:`. Leaving the block calls `runner.close()`, which removes the
temporary work folder the runner owns. A `work_dir` or `output_dir` you supply stays on disk.

#### Runner methods

Optional keywords below include `output_dir` (default: fresh folder under `work_dir`) for image
runs, `plots=False` for single-image and many-image runs to save annotated PNGs, and `timeout=None`
to inherit the runner's time limit. `database()` and `build_database()` also accept `timeout`.
Use a dedicated output folder for each run. The runner clears recognized output names before
writing new results there.

| Method | What it does and returns |
|---|---|
| `generate(generation=None, camera=None)` | Simulates one image with the supplied [GenerationConfig](#generationconfig) and [Camera](#camera), or their defaults. Returns a [PipelineResult](#results) with the known answer. |
| `run_generated(generation=None, camera=None, *, centroid=None, star_id=None, attitude=None, comparison=None)` | Simulates an image, runs the chosen stages, and scores their outputs. `comparison` defaults to [`ComparisonConfig()`](#stage-configs). Returns a `PipelineResult`. |
| `run_image(image, camera=None, *, centroid=None, star_id=None, attitude=None)` | Runs the chosen stages on a PNG or [pixels](#images). Also accepts a `Shot`, `Solution`, or `PipelineResult` with an existing image. An omitted camera uses the result's camera if available, otherwise `Camera()`. Requires `centroid`. Returns a `PipelineResult`. |
| `identify(image, camera=None, *, centroid=None, star_id=None, attitude=None)` | Calls `run_image()` with all three stages. Each omitted config uses its constructor defaults. |
| `run_generated_many(generations, camera=None, *, centroid=None, star_id=None, attitude=None, comparison=None, max_workers=1, return_exceptions=False)` | Runs `run_generated()` for each `GenerationConfig` in the iterable. Returns a list of results in input order. `max_workers` controls concurrent runs, with `None` using one per CPU. With `return_exceptions=True`, a per-image `LostError` occupies that image's slot. If you give `output_dir`, each image gets a numbered folder inside it. |
| `run_generated_batch(num_images, generation=None, camera=None, *, centroid=None, star_id=None, attitude=None, comparison=None)` | Uses a single LOST process for `num_images` simulations. `GenerationConfig(random_attitudes=True)` varies the attitude. Returns a [BatchResult](#results) containing summary values. |
| `database(config=None)` | Builds or reuses a database for the given `DatabaseConfig` or the runner default. Returns a [DatabaseResult](#results). |
| `build_database(config=None, output_path=None)` | Builds a database at the given path. An omitted path uses `database()`. Returns a `DatabaseResult`. |
| `check_attitude(result, *, brightest=5, radius_px=4.0, min_seen=3)` | Checks a `PipelineResult` against the runner's catalog in Python. Returns an [AttitudeCheck](#checking-an-attitude) or `None` if there is no attitude. |

#### Choosing stages

Pass `centroid=CentroidConfig()` to find spots, `star_id=StarIdConfig()` to match them to
catalog stars, and `attitude=AttitudeConfig()` to estimate orientation. See [Stage configs](#stage-configs)
for options. In `run_image()` and the generated runs, `None` skips that stage. For a PNG input, star
ID requires centroid detection and attitude estimation requires both earlier stages. For a
simulated input, star ID can use the generated positions directly if you omit `centroid`.
You can skip both stages to estimate attitude from the simulator's star identities. Set
`GenerationConfig(centroids_only=True)` for a generated run with positions and no pixels.
That setting requires skipping the centroid detection stage.

#### GenerationConfig

Create with `from lost_api import GenerationConfig` and, for example,
`GenerationConfig(x_resolution=512, y_resolution=512, exposure=1.0, seed=7)`.
The [simulation flags](COMMANDS.md#generationconfig) map to the LOST generator.
Exposure and readout share the same simulation time unit as the light rate and motion settings.
For the simulation model, see [LOST's image generator](https://github.com/UWCubeSat/lost/blob/master/src/io.cpp).

| Field | Default | Meaning |
|---|---|---|
| `x_resolution`, `y_resolution` | `1024`, `1024` | Width and height in pixels. |
| `ra_deg`, `de_deg`, `roll_deg` | `88`, `7`, `0` | Right ascension, declination, and roll in degrees. Declination is between -90 and 90. |
| `random_attitudes` | `False` | Choose an attitude from the random generator for each image, ignoring the fixed angles. |
| `seed` | `394859` | Integer that starts the random generator for noise and random attitudes. Use the same settings and build to reproduce a run. LOST's random engine treats seeds 0 and 1 alike. |
| `time_based_seed` | `False` | Use the clock to choose a seed. |
| `exposure` | `0.2` | How long each pixel collects light, in simulation time units. It affects brightness and motion blur. |
| `zero_mag_photons` | `20000.0` | Signal from a magnitude-zero star in photoelectrons per time unit. A photoelectron represents light detected by the sensor. Increase this or exposure to make more stars detectable. |
| `saturation_photons` | `150.0` | Photoelectrons per pixel needed for full brightness before noise. |
| `spread_stddev` | `1.0` | Width of a star's simulated light spread, as the standard deviation of a bell-shaped profile in pixels. |
| `oversampling` | `4` | Number of sample points per pixel used to approximate its brightness. Use a perfect square such as 1, 4, or 9. |
| `shot_noise` | `True` | Simulate random variation in the number of light particles a pixel receives. |
| `dark_current` | `0.1` | Background signal from the sensor even without light, as a fraction of full brightness. LOST uses a scale from 0 to 1. |
| `read_noise_stddev` | `0.05` | Standard deviation of random sensor readout noise. A value of 1.0 represents one full black-to-white brightness range. |
| `blur_ra_deg`, `blur_de_deg`, `blur_roll_deg` | `0`, `0`, `0` | Angles in degrees describing the relative camera rotation over one simulation time unit. Camera motion spreads the spots during exposure. |
| `readout_time` | `0` | Time over which the row exposures are staggered, in the same units as `exposure`. Zero disables this rolling-shutter effect. |
| `false_stars` | `0` | Number of artificial stars added at random positions over the whole sky. |
| `false_min_mag`, `false_max_mag` | `8.0`, `1.0` | Magnitudes of the dimmest and brightest artificial stars, respectively. The brightest limit must be numerically less than or equal to the dimmest limit. |
| `cutoff_mag` | `6.0` | Magnitude at which a catalog star has a 50% chance of being included in the generated input positions. Values of 100 or more disable this brightness selection. |
| `perturb_centroids_stddev` | `0.0` | Standard deviation, in pixels, of random shifts to generated input positions. |
| `centroids_only` | `False` | With `True`, compute star positions and skip image rendering. |
| `interesting_threshold` | `None` (LOST uses `0.05`) | Light threshold, in photons, used to stop drawing a star's dim outer edge. Setting it requires the LOST build with `--generate-interesting-threshold`. |
| `extra_options` | `{}` | Dictionary of extra command-line option names and values. For example, `{"generate-obstruct": 2}` sends `--generate-obstruct 2` to a custom LOST build that supports it. See [flag formatting](COMMANDS.md#config-fields-and-their-flags). |

#### Stage configs

Construct each class with named settings and pass it to the corresponding stage, for example
`centroid=CentroidConfig(brightest_only=10)`. All four classes can be imported from `lost_api`.
A default of `None` for an optional setting leaves that option to LOST.

**`CentroidConfig`** chooses how to find spots in an image and which detections to keep.

| Field | Default | Meaning |
|---|---|---|
| `algorithm` | `"cog"` | `"cog"` (center of gravity) uses a brightness-weighted center. `"iwcog"` repeatedly refines a weighted center. `"dummy"` makes random positions for testing. |
| `dummy_stars` | `None` (LOST uses `5`) | Number of random positions to make with `"dummy"`. |
| `magnitude_filter` | `None` | Drop detections whose LOST score is below this value. LOST scores a detection by the number of pixels in its spot, which grows with brightness. |
| `brightest_only` | `None` | Keep at most this many of the brightest detections. |

**`StarIdConfig`** chooses how to match detections to catalog stars. Pyramid compares angular
distances in small groups. Geometric voting counts support from compatible star pairs. Tetra
matches groups of four stars using the ratios of the distances between them. With
`algorithm="tetra"`, use a database with a Tetra section, as shown in [DatabaseConfig](#databaseconfig).

| Field | Default | Meaning |
|---|---|---|
| `algorithm` | `"py"` | `"py"` selects Pyramid, `"gv"` geometric voting, `"tetra"` Tetra, and `"dummy"` random identifications for testing. |
| `database` | `None` | Path to a database file, a `DatabaseConfig` to build and reuse, or `None` for the runner default. |
| `angular_tolerance_deg` | `0.04` | Allowed angular error from centroid measurements, in degrees, for methods that use this setting. |
| `false_stars_estimate` | `500` | Pyramid's estimate of how many false stars, meaning spots without a catalog match, are present over the whole sky. |
| `max_mismatch_probability` | `0.001` | Maximum estimated probability of a wrong match for methods that use this setting. A value of `0.001` is 0.1%. |
| `tetra_pairing` | `None` (LOST uses `"triad"`) | How to pair the four observed stars with the four catalog stars after matching a pattern. `"triad"` tries every pairing and chooses the one that fits the estimated attitude best. `"centroid-radius"` pairs them by distance from the center of the pattern. |
| `tetra_pattern_search_range` | `None` (LOST uses `0.001`) | How far from the observed distance ratios Tetra searches for candidate patterns. The ratios have no units. |
| `tetra_pattern_match_tolerance` | `None` (LOST uses `0.001`) | Largest allowed difference between measured and catalog distance ratios when Tetra checks a candidate. |

**`AttitudeConfig`** chooses how to estimate the rotation that aligns identified stars with their
catalog directions.

| Field | Default | Meaning |
|---|---|---|
| `algorithm` | `"dqm"` | `"dqm"` selects Davenport's Q method, `"triad"` selects TRIAD (uses two star directions), and `"quest"` selects the Quaternion Estimator. |

**`ComparisonConfig`** sets the tolerances for scoring simulated runs. For example,
`comparison=ComparisonConfig(attitude_threshold_deg=0.5)` counts answers within half a degree.

| Field | Default | Meaning |
|---|---|---|
| `centroid_threshold_px` | `2.0` | Match radius in pixels around a known spot position. It also sets which nearby catalog IDs are eligible when scoring star identification. |
| `attitude_threshold_deg` | `1.0` | Maximum rotation error in degrees for an attitude to count as correct. |

See [LOST's command-line option definitions](https://github.com/UWCubeSat/lost/blob/master/src/main.cpp)
for the underlying options.

#### DatabaseConfig

Import `DatabaseConfig` from `lost_api`. Build a database from the catalog with
`runner.database(DatabaseConfig(max_stars=4000))`, or give that config to
`StarIdConfig(database=...)` so LOST builds it when needed. The runner caches the
file using the settings, the program, and the catalog. A database has at least one of these
lookup sections.

- A *kvector* is an index of angular distances between pairs of catalog stars. Pyramid and
  geometric voting use it to find pairs in a range of angles.
- A *Tetra* section indexes four-star patterns by ratios of their side lengths. Tetra uses those
  ratios to look up patterns with the same shape.

| Field | Default | Meaning |
|---|---|---|
| `max_stars` | `5000` | Maximum number of the brightest eligible catalog stars to keep. |
| `min_mag` | `None` (LOST uses `100`) | Exclude catalog stars dimmer than this magnitude. |
| `min_separation_deg` | `0.08` | Exclude stars this close to another catalog star, in degrees. |
| `kvector` | `True` | Include the pair-distance index. |
| `kvector_min_distance_deg`, `kvector_max_distance_deg` | `0.2`, `15.0` | Smallest and largest pair angles to index, in degrees. The minimum must be less than the maximum. |
| `kvector_distance_bins` | `10000` | Number of intervals into which the angle range is divided. |
| `tetra` | `False` | Include the four-star pattern index. |
| `tetra_max_fov_deg` | `12.0` | Maximum angular separation allowed between stars in a Tetra pattern, in degrees. Use at least the FOV across the widest image side. |
| `tetra_edge_ratio_bins` | `50` | Number of intervals into which the distance ratios are divided for pattern lookup. |
| `tetra_pattern_stars_per_fov` | `10` | Limit on nearby stars when choosing Tetra pattern stars. The neighborhood radius is half `tetra_max_fov_deg`. |
| `swap_integer_endianness`, `swap_decimal_endianness` | `False`, `False` | Reverse the byte order used to store whole numbers or floating-point numbers, respectively. These settings are for a machine that reads the bytes in the opposite order. |

For example, `DatabaseConfig.for_camera(camera, (1024, 1024), algorithm="tetra")` returns a config
for a 1024 by 1024 pixel image. It enables only Tetra, sets `max_stars=10000`, and sets the pattern
angle limit to 1.25 times the wider of the horizontal and vertical fields of view. It rounds up
to a whole degree and clamps the result to 12 through 180 degrees. For `"py"` (the default)
and `"gv"` it uses the default kvector settings if they pass the coverage check. Otherwise it sets
the maximum pair angle to the diagonal FOV rounded up (up to 180 degrees), and the minimum to the
smaller of 0.2 degrees and half the diagonal FOV.

`pipeline.database_problem(config, algorithm, camera, resolution)` takes a `DatabaseConfig`, a
star ID code, a `Camera`, and a `(width, height)` in pixels. It returns an explanation or `None`
if its checks pass. It checks for the required section. For kvector, the minimum pair angle must
be smaller than the diagonal FOV and the maximum must be at least half the widest side's FOV.
For Tetra, `tetra_max_fov_deg` must cover the widest side's FOV. When resolving a config, the runner
rejects a missing required section and emits `LostWarning` for a coverage mismatch if the image
size is known. When given a database file path, it checks that the file exists.

#### Checking an attitude

Use `runner.check_attitude(result)` with a [PipelineResult](#results), or import
`check_attitude` from `lost_api` and pass `check_attitude(result, catalog_path)` to choose a
catalog file. Either returns `None` if the result has no attitude. A result with an attitude
needs a known image size.

By default, the check takes up to `brightest=5` predicted stars that fall at least 3 pixels
inside the image edge. It matches each, brightest first, to the nearest unused detected position
within `radius_px=4.0` pixels. If the run used generated input positions in place of a centroid
stage, it uses those positions. The result passes if at least `min_seen=3` stars match. You can
pass these three settings by name.

The returned `AttitudeCheck` has `passed`, `seen` (number matched), `min_seen`, `radius_px`, and
`predicted` (a tuple of `PredictedStar` objects in brightness order). Each predicted star has
`catalog_id`, `magnitude`, `x` and `y` in pixels, and `seen` indicating whether it matched.

### Known issue: confident wrong answers

On noisy images, LOST can report star matches even when every match is wrong. The estimated
attitude can be tens of degrees off. For simulated images, look at
`star_id_comparison.num_incorrect` and `Centroid.correctly_identified` in the [results](#results).

The [attitude check](#checking-an-attitude) compares the positions of the brightest predicted stars
with the detections. Tasks expose the verdict as `Solution.passed_check`.
It is a heuristic, measured only on generated images:
`tasks.evaluate(images=100, methods=["pyramid", "tetra"], vary={"read_noise_stddev": [0.05, 0.1,
0.15]})`, 600 images of 1024x1024 pixels with a 20 degree field of view, gave:

| Read noise | Pyramid wrong | Tetra wrong |
|---|---|---|
| 0.05 | 0 of 100 | 0 of 100 |
| 0.10 | 24 of 100 | 1 of 100 |
| 0.15 | 75 of 100 | 55 of 100 |

Over these 600 simulated solve attempts, using the solver's own detections, the check failed all
155 answers more than 1 degree off (each matched at most 2 of the 5 brightest
predicted stars). It also failed 2 of the 374 answers within 1 degree. Treat answers that fail the
check as no answer. Real cameras with other optics, noise or star brightness may behave differently,
so check a sample of your own images where you can.

### Results

A `PipelineResult` is returned by a runner's single-image methods. The object holds data parsed
from LOST's files and the paths needed to load those files later.

| Field or method | Meaning |
|---|---|
| `attitude`, `attitude_attempted` | Estimated `Attitude` or `None`, and whether the attitude stage ran. |
| `expected_attitude`, `attitude_error_deg` | Known `Attitude` for generated runs and the smallest rotation error in degrees. The error is `None` when an attitude is missing or invalid. |
| `expected_centroids` | Expected positions of all simulated stars in view, including artificial stars. |
| `input_centroids` | Generated positions available to star ID when centroid detection is skipped. Generation can drop dim positions and add position error. |
| `actual_centroids`, `identified_stars` | Positions reported by LOST, and the subset with a catalog ID assigned. If star ID used generated input positions, those are the positions it reports. |
| `centroid_comparison`, `star_id_comparison`, `attitude_comparison`, `timing` | The scores and time measurements described below. |
| `source`, `image_path`, `resolution` | `source` is `"generated"` or `"image"`. `image_path` is the input or generated PNG path, or `None` if there are no pixels. `resolution` is `(width, height)` in pixels from the generation settings or PNG, or `None` if unknown. |
| `output_dir`, `plots` | Run folder and a dictionary from plot names to annotated PNG paths. |
| `command`, `args`, `command_line` | The executable and its arguments, the arguments alone, and the command quoted for a Linux or macOS shell. |
| `stdout`, `stderr`, `metrics` | Standard output, standard error, and the combined key-value data from the text output files. See [the file mapping](COMMANDS.md#output-files-and-result-fields). |
| `camera`, `generation`, `stages` | The `Camera` used, the `GenerationConfig` for a generated run, and a dictionary of configs for stages that ran. Pass `**result.stages` to reuse those stage settings. |
| `load_image()`, `load_gray_image()` | Read the PNG as a NumPy array if NumPy is installed or a `GrayImage` otherwise. `load_gray_image()` always returns a `GrayImage`. |

An `Attitude` holds `ra_deg`, `de_deg`, and `roll_deg`, plus a sky-to-camera quaternion with
the scalar first, `(real, i, j, k)`. `attitude.angle_to(other)` returns the smallest rotation
between two attitudes in degrees.

A `Centroid` gives one position. `index` is its number in the output, and `x` and `y` are
pixel coordinates from the upper-left corner. `catalog_id` is the assigned or known catalog ID,
or `None` if there is no ID. `expected_catalog_ids` lists acceptable IDs for this position
when available. `correctly_identified` checks whether the assigned ID is among them. It is `None`
when the assigned ID or acceptable ID list is missing.

| Result type | Fields |
|---|---|
| `CentroidComparison` | `num_correct` and `num_extra` are average counts of matched and extra positions per image. `mean_error_px` is the mean position error in pixels. |
| `StarIdComparison` | `num_images_correct` counts images with at least one right ID and no wrong IDs. `num_images_incorrect` counts images with any wrong ID. Single-image results can also have `num_correct` (right matches), `num_incorrect` (wrong matches), and `num_total` (input positions close to a known catalog star). |
| `AttitudeComparison` | `mean_error_deg` averages the rotation error of correct answers. `availability` and `error_rate` give the fractions of all images with correct and wrong attitudes, respectively. Correct means within the configured threshold. |
| `TimingStats` | Each entry in `timing` is keyed by `"centroiding"`, `"starid"`, `"attitude"`, or `"total"`. It holds the mean, minimum, maximum and 95th percentile run times as `average_ns`, `min_ns`, `max_ns`, and `p95_ns` in nanoseconds. `average_ms` is the mean in milliseconds. |

A `BatchResult` comes from `run_generated_batch()`. It has `num_images`, the comparison, timing,
command and text fields above, and `mean_num_expected_centroids`, `mean_num_input_centroids`, and
`mean_num_actual_centroids`. These last fields give the average counts per image when reported.

A `DatabaseResult` comes from `database()` or `build_database()`. It has `path`, the database file
location, `config`, the settings used, and `cached`, which is true if an existing file was reused.
`size_bytes` reads the file size in bytes. For a new build, `command` and `stderr` record the
invocation and any standard error text.

### Images

Give the solver a PNG path, a `GrayImage`, or pixel data. A two-dimensional NumPy `uint8` array
stores brightness as integers from 0 to 255, with shape `(height, width)`. The image conversion
also accepts nested rows of integers or a NumPy RGB or RGBA array with compatible values.

Import `GrayImage`, `read_png`, and `write_png` from `lost_api`.

| Constructor or function | Meaning |
|---|---|
| `GrayImage(width, height, pixels)` | An 8-bit grayscale image. Give width and height in pixels and one byte per pixel, row by row. For example, `GrayImage(2, 1, bytes([0, 255]))` stores a black pixel followed by a white one. |
| `GrayImage.from_array(array)` | Convert supported pixel data to a `GrayImage`. |
| `read_png(path, *, lost_view=False)` | Read a PNG as a `GrayImage`. `lost_view=True` applies LOST's grayscale conversion even to gray pixels, which makes full-scale values about 1% darker. |
| `write_png(path, image)` | Write supported pixel data or a `GrayImage` as a grayscale PNG and return its path. |

Use `image[y, x]` to read a pixel by zero-based row and column. `image.shape` gives
`(height, width)`. `image.to_numpy()` copies the pixels into a 2-D array and requires NumPy.

### Errors

Import these exceptions from `lost_api`. Catch `LostError` to handle errors reported by the
library. It is the base class for the errors below.

| Error | When it occurs |
|---|---|
| `LostConfigError` | The API rejects settings, an input file, or a stage combination. |
| `LostBinaryNotFoundError` | The LOST executable or catalog cannot be located. |
| `LostBuildError` | The runner cannot build LOST with `make release`. `output` holds build output when available. |
| `LostExecutionError` | LOST fails. `command` is the invocation, `returncode` is the exit status, and `stdout` and `stderr` are the captured text. `diagnostics` lists error lines and `crashed` flags exit codes associated with a crash. |
| `LostUnsupportedOptionError` | LOST rejects an unknown option. `option` holds its name. |
| `LostTimeoutError` | The process exceeds its time limit. |

`LostWarning` is a warning the runner can emit when a database config does not cover the camera's view.

### Raw layer

Import with `from lost_api import raw`. Supply command-line arguments to `lost` and read the
captured text. For example, this prints the manual for the pipeline command.

```python
from lost_api import raw

run = raw.run(["pipeline", "--help"])
print(run.stdout)
```

| Function | Meaning |
|---|---|
| `run(args, *, cwd=None, timeout=None, lost=None)` | Runs `lost` with a sequence of arguments or a string split using shell-style quoting. It also accepts a leading `lost` or `lost.exe` token. `cwd` is the working directory for relative paths and defaults to the current directory. `timeout` is in seconds and defaults to no limit. `lost` defaults to `raw.binary()`. Returns `RawRun`, or raises a [LOST error](#errors) on failure. |
| `help(command="pipeline")` | Runs `lost pipeline --help` by default and returns its standard output as a string. Pass `"database"` for database help. |
| `read_output(path)` | Reads an output text file with a key and a value on each line. Returns a dictionary with integer, float, or string values, or an empty dictionary if the file is absent. |
| `binary()` | Returns the shared `LostBinary` used by raw calls. It finds the program and its catalog by the same rules as the [runner](#lostrunner). To choose a program yourself, import `LostBinary` from `lost_api` and supply `LostBinary(path, catalog_path=...)` to `raw.run(..., lost=...)`. |

A `RawRun` contains `stdout`, `stderr`, `cwd`, `command` (executable and arguments), `args`
(arguments alone), and `command_line` (quoted for a Linux or macOS shell).

To replay a pipeline invocation, use
`raw.run(result.args, cwd=result.output_dir, lost=runner.binary)` while the output folder and input
still exist. The saved arguments point to the original output paths, so the replay overwrites
files at those paths. [COMMANDS.md](COMMANDS.md) maps the Python calls to their LOST commands.

## Changes to LOST

This repository builds on [upstream LOST](https://github.com/UWCubeSat/lost). Use the executable
built from this repository or shipped with its wheel. The wrapper relies on these C++ changes.

- Text output uses full precision.
- `--print-actual-centroids` writes expected IDs to its output file. It also works when star ID
  uses simulated positions directly.
- `--generate-interesting-threshold` lets the caller set the simulator's light threshold for drawing stars.
- The Windows build uses MinGW. It writes binary outputs in binary mode and provides `rand_r`
  in `src/portability.hpp`.

To merge newer upstream code, run `git fetch upstream` and `git merge upstream/master`, rebuild, and
run the tests. The option-mapping tests compare Python's flags and defaults with LOST's command help
when the executable is available.

## Tests

From the source checkout, with the environment active, run the tests against the installed
package. Tests that need `lost` run when an executable is available.

```bash
python -m unittest discover -s python/tests -t python/tests
```

## Building wheels

Start from a source install with the virtual environment active.

```bash
python -m pip install build patchelf auditwheel cibuildwheel
```

| Goal | Command | Output |
|---|---|---|
| Linux wheel (requires Docker) | `cibuildwheel --platform linux --output-dir wheelhouse` | `wheelhouse/*manylinux_2_28*.whl` |
| Windows wheel (requires Docker on Linux or WSL) | `bash packaging/build-windows-wheel.sh` | `wheelhouse/*win_amd64.whl` |
| macOS wheel (on a Mac) | `bash packaging/macos-build-and-test.sh` | `wheelhouse/*macosx*.whl` and a test report |
| Source package (builds LOST when installed) | `python -m build --sdist` | `dist/*.tar.gz` |
| All builds on GitHub | Run the **Build wheels** workflow in the repository's Actions tab. | Downloadable build files |

To release, update `__version__` in `python/lost_api/__init__.py`, build the files above, and publish
them with `gh release create vX.Y.Z wheelhouse/*.whl dist/*.tar.gz`. Update the version in the
release link, wheel links, and install commands in [Option 1](#option-1-install-a-prebuilt-wheel).

For a Mac build and test, send the source package and [Mac build instructions](packaging/MAC-TESTING.md).
