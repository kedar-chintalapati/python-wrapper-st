# Python functions and the LOST commands they run

`lost` is the command-line program behind `lost_api`. `lost pipeline` generates or processes an
image. `lost database` builds the lookup file used to match bright spots to known stars.
A *flag* is a named command-line option such as `--fov 20`. The example sets a horizontal
field of view of 20 degrees. See the README for [star-tracking terms](README.md#key-terms)
and the meaning of each [Python setting](README.md#pipeline-layer).

In the templates below, `DIR` is the run's output folder, `IMAGE` is the input PNG path, and
`DB` is the resolved database file path. Square brackets mark argument groups to fill in
or omit as described. The indented lines continue the same command. Each pipeline run uses
`DIR` as its working directory. See [runner settings](README.md#lostrunner) for where the
folders go and how long the files last.

A `PipelineResult`, `BatchResult`, or `RawRun` has `command_line` for the completed invocation,
quoted for a Linux or macOS shell. `command` gives the executable and arguments as individual
strings. `args` gives just the arguments.

## Tasks layer

The [tasks reference](README.md#tasks-layer) explains settings and return values.
Each task calls the pipeline layer as follows.

| Function | Calls and commands |
|---|---|
| `tasks.simulate(...)` | Calls `LostRunner.generate(...)` to run one `lost pipeline --generate 1 ...`. It starts from the generation settings, applies named overrides, then applies the attitude argument. |
| `tasks.solve(...)` | Calls `LostRunner.run_image(...)` with all three stages on a PNG or on pixels saved to a PNG. It runs `lost pipeline --png IMAGE ...`. When given a result with known truth, it scores the solve in Python. |
| `Shot.solve(...)` | Calls `tasks.solve(...)` on the shot's PNG, with the shot's camera and known truth available. |
| `tasks.evaluate(...)` | Calls `LostRunner.run_generated_many(...)` per method and settings combination. Each image runs `lost pipeline --generate 1 ...` and is scored against its known attitude. |

When the star ID settings supply no database and the image size is known, `solve()` and
`evaluate()` select settings with `DatabaseConfig.for_camera(...)`. The runner builds a
`lost database` file when that config has no cached file. The sky check runs in Python.
It reads the star catalog and compares predicted positions with detected positions.

## Pipeline layer

The functions below are methods of [LostRunner](README.md#lostrunner). A stage is a step
of the tracker. A stage config selects that step and its settings.

### Database build

`database(config=None)` and `build_database(config=None, output_path=None)` run this when
building a file.

```text
lost database [DatabaseConfig flags] --output TEMP
```

`TEMP` is a temporary file beside the destination. The runner renames it to the final path
after a successful build. `database()` keeps files under `cache_dir/databases/` and reuses
a matching file if it exists and is nonempty. `build_database()` uses that cache if you omit
`output_path`. A pipeline call that needs a database may build it before running `lost pipeline`.

### Generate one image

`generate(generation=None, camera=None)` runs this command with the supplied
[GenerationConfig](README.md#generationconfig) and [Camera](README.md#camera) or their defaults.

```text
lost pipeline [Camera flags] --generate 1 [GenerationConfig flags] [ComparisonConfig flags]
  --plot-raw-input DIR/raw_input.png
  --print-input-centroids DIR/input_centroids.txt
  --print-expected-centroids DIR/expected_centroids.txt
  --print-expected-attitude DIR/expected_attitude.txt
```

`centroids_only=True` skips the pixel data, so the command leaves out `--plot-raw-input`.
With pixels and `plots=True`, the runner adds `--plot-input DIR/input.png` and
`--plot-expected DIR/expected.png`. These images mark the generated input and expected
star positions.

### Track stars in a generated image

`run_generated(...)` uses the [generate command](#generate-one-image) with three changes.

1. It inserts the [stage flags](#stages-and-comparison) before the `ComparisonConfig` flags.
   A star ID stage adds `--database DB` before its other flags.
2. It inserts the applicable outputs from the table below after `--print-expected-attitude`.
3. With `plots=True`, pixels, and a centroid or star ID stage, it adds
   `--plot-output DIR/output.png` and `--plot-centroid-indices DIR/centroid_indices.png` after
   the other plot flags. These mark the tracker output and label the spots by their position
   in the centroid list.

| If this stage runs | Output flags, in command order |
|---|---|
| Centroid or star ID | `--print-actual-centroids DIR/actual_centroids.txt` (once even if both run) |
| Attitude | `--print-attitude DIR/attitude.txt` |
| Centroid | `--compare-centroids DIR/compare_centroids.txt` |
| Star ID | `--compare-star-ids DIR/compare_star_ids.txt` |
| Attitude | `--compare-attitudes DIR/compare_attitudes.txt` |
| Any stage | `--print-speed DIR/speed.txt` |

### Track stars in an input image

`run_image(...)` reads a PNG. If you pass [pixel data](README.md#images), it first writes
the pixels to `DIR/input_image.png` and uses that path as `IMAGE`.

```text
lost pipeline --png IMAGE [Camera flags] [stage flags]
  --print-actual-centroids DIR/actual_centroids.txt
  [--print-attitude DIR/attitude.txt]
  --print-speed DIR/speed.txt
```

The command includes `--print-attitude` when the attitude stage runs. The stage flags include
`--database DB` when star ID runs. `plots=True` adds `--plot-output DIR/output.png` and
`--plot-centroid-indices DIR/centroid_indices.png`. `identify(...)` calls `run_image(...)`
with all three stages, supplying defaults for any stage you omit. Both methods treat the PNG
as an image with no known answer, so these commands request neither expected values nor scores.

### Generate many separate runs

`run_generated_many(generations, ...)` runs the [single-image tracking command](#track-stars-in-a-generated-image)
once per generation config, building a needed database from a config ahead of the image runs.
With `output_dir`, each image gets a subfolder such as `image_0000` or `image_0001` inside it.
Otherwise each gets a fresh run folder under the runner's work folder.

### Generate one batch

`run_generated_batch(num_images, ...)` passes the image count `NUM_IMAGES` to one LOST process
and returns [summary statistics](README.md#results).

```text
lost pipeline [Camera flags] --generate NUM_IMAGES [GenerationConfig flags] [stage flags]
  [ComparisonConfig flags]
  --print-input-centroids DIR/input_centroids.txt
  --print-expected-centroids DIR/expected_centroids.txt
  [--print-actual-centroids DIR/actual_centroids.txt]
  [--compare-centroids DIR/compare_centroids.txt]
  [--compare-star-ids DIR/compare_star_ids.txt]
  [--compare-attitudes DIR/compare_attitudes.txt]
  [--print-speed DIR/speed.txt]
```

The optional flags use the same stage conditions as in
[the single-image command](#track-stars-in-a-generated-image).
With more than one image, LOST writes averages and totals for this command.

### Python-only helpers

`LostRunner.check_attitude()` and the standalone `check_attitude()` perform the
[sky check](README.md#checking-an-attitude) in Python. Config constructors, camera math,
`DatabaseConfig.for_camera()`, `database_problem()`, and the Python image and result helpers
also run no `lost` command.

## Raw layer

These functions use the `LostBinary` program and catalog handle described in the [raw reference](README.md#raw-layer).

| Function | Command |
|---|---|
| `raw.run(args, ...)` | `lost ARGS`. `ARGS` is the argument sequence or the tokens parsed from your string. An optional leading `lost` or `lost.exe` is stripped. The wrapper sets `LOST_BSC_PATH` to the catalog file path. |
| `raw.help(command="pipeline")` | `lost COMMAND --help`, where `COMMAND` is `pipeline` or `database`. |
| `raw.binary()`, `raw.read_output(path)` | No LOST command. The first returns the program and catalog handle, and the second parses a text output file. |

The underlying `LostBinary.run(args, ...)` also invokes `lost ARGS`, and
`LostBinary.help_text(command)` invokes `lost COMMAND --help`. `LostBinary.build()`
compiles LOST with `make release`.

## Config fields and their flags

The wrapper sends a named field as `--flag value`. Fields set to `None` are normally omitted
so LOST uses its default. Boolean flags use a single argument, `--flag=true` or `--flag=false`.
The database switches `--kvector` and `--tetra` take no value. The wrapper includes them when
true and omits them when false. It sends each section's settings only when that section is enabled.
`StarIdConfig.database=None` selects a database automatically and the command uses its file path.

### Camera

See [camera settings and units](README.md#camera).

| Field | Flag |
|---|---|
| `fov_deg` | `--fov` |
| `focal_length_mm` | `--focal-length` |
| `pixel_size_um` | `--pixel-size` |

### GenerationConfig

See [simulation settings and units](README.md#generationconfig).

| Field | Flag |
|---|---|
| `x_resolution` | `--generate-x-resolution` |
| `y_resolution` | `--generate-y-resolution` |
| `centroids_only` | `--generate-centroids-only` |
| `zero_mag_photons` | `--generate-zero-mag-photons` |
| `saturation_photons` | `--generate-saturation-photons` |
| `spread_stddev` | `--generate-spread-stddev` |
| `shot_noise` | `--generate-shot-noise` |
| `dark_current` | `--generate-dark-current` |
| `read_noise_stddev` | `--generate-read-noise-stddev` |
| `ra_deg` | `--generate-ra` |
| `de_deg` | `--generate-de` |
| `roll_deg` | `--generate-roll` |
| `random_attitudes` | `--generate-random-attitudes` |
| `blur_ra_deg` | `--generate-blur-ra` |
| `blur_de_deg` | `--generate-blur-de` |
| `blur_roll_deg` | `--generate-blur-roll` |
| `exposure` | `--generate-exposure` |
| `readout_time` | `--generate-readout-time` |
| `oversampling` | `--generate-oversampling` |
| `false_stars` | `--generate-false-stars` |
| `false_min_mag` | `--generate-false-min-mag` |
| `false_max_mag` | `--generate-false-max-mag` |
| `perturb_centroids_stddev` | `--generate-perturb-centroids` |
| `cutoff_mag` | `--generate-cutoff-mag` |
| `seed` | `--generate-seed` |
| `time_based_seed` | `--generate-time-based-seed` |
| `interesting_threshold` | `--generate-interesting-threshold` |
| `extra_options` | each key becomes `--key value` (`--key=value` for true/false, bare `--key` for `None`) |

### Stages and comparison

See [stage and scoring settings](README.md#stage-configs).

| Field | Flag |
|---|---|
| `CentroidConfig.algorithm` | `--centroid-algo` |
| `CentroidConfig.dummy_stars` | `--centroid-dummy-stars` |
| `CentroidConfig.magnitude_filter` | `--centroid-mag-filter` |
| `CentroidConfig.brightest_only` | `--centroid-filter-brightest` |
| `StarIdConfig.database` | `--database` (resolved to a file path) |
| `StarIdConfig.algorithm` | `--star-id-algo` |
| `StarIdConfig.angular_tolerance_deg` | `--angular-tolerance` |
| `StarIdConfig.false_stars_estimate` | `--false-stars-estimate` |
| `StarIdConfig.max_mismatch_probability` | `--max-mismatch-probability` |
| `StarIdConfig.tetra_pairing` | `--tetra-pairing` |
| `StarIdConfig.tetra_pattern_search_range` | `--tetra-pattern-search-range` |
| `StarIdConfig.tetra_pattern_match_tolerance` | `--tetra-pattern-match-tolerance` |
| `AttitudeConfig.algorithm` | `--attitude-algo` |
| `ComparisonConfig.centroid_threshold_px` | `--centroid-compare-threshold` |
| `ComparisonConfig.attitude_threshold_deg` | `--attitude-compare-threshold` |

### DatabaseConfig

See [database settings](README.md#databaseconfig), including the kvector pair index and Tetra pattern index.

| Field | Flag |
|---|---|
| `max_stars` | `--max-stars` |
| `min_mag` | `--min-mag` |
| `min_separation_deg` | `--min-separation` |
| `kvector` | `--kvector` |
| `kvector_min_distance_deg` | `--kvector-min-distance` |
| `kvector_max_distance_deg` | `--kvector-max-distance` |
| `kvector_distance_bins` | `--kvector-distance-bins` |
| `tetra` | `--tetra` |
| `tetra_max_fov_deg` | `--tetra-max-fov` |
| `tetra_edge_ratio_bins` | `--tetra-edge-ratio-bins` |
| `tetra_pattern_stars_per_fov` | `--tetra-pattern-stars-per-fov` |
| `swap_integer_endianness` | `--swap-integer-endianness` |
| `swap_decimal_endianness` | `--swap-decimal-endianness` |

## Output files and result fields

The runner parses text into the [result fields](README.md#results) below. It also keeps the
merged key-value data from the text files in `metrics`. Batch results expose average centroid
counts through the `mean_num_*_centroids` fields when LOST provides them.

| File | What it contains and where to find it |
|---|---|
| `raw_input.png` | Generated image. Its path is `image_path` and `load_image()` reads its pixels. |
| `input_centroids.txt` | Generated input positions in `input_centroids`. |
| `expected_centroids.txt` | Known simulated star positions in `expected_centroids`. |
| `expected_attitude.txt` | Known simulated camera orientation in `expected_attitude`. |
| `actual_centroids.txt` | Reported positions in `actual_centroids`. Those with catalog IDs are in `identified_stars`. |
| `attitude.txt` | Estimated orientation in `attitude`. |
| `compare_centroids.txt` | Detection scores in `centroid_comparison`. |
| `compare_star_ids.txt` | Catalog match scores in `star_id_comparison`. |
| `compare_attitudes.txt` | Orientation scores in `attitude_comparison`. |
| `speed.txt` | Run-time measurements in `timing`. |
| `input.png`, `expected.png`, `output.png`, `centroid_indices.png` | Paths to annotated images in `plots` when requested and written. |
