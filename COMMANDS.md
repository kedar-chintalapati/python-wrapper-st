# Python functions and the LOST commands they run

Each pipeline call runs one `lost` command, plus a `lost database` command first when the
database it needs is not cached yet. `run_generated_many` runs one command per image. A pipeline,
batch or raw result's `command_line` shows the exact command. `DIR` below is the run's output folder.

## Tasks layer (`lost_api.tasks`)

Task functions call pipeline-layer methods, so their commands are the ones listed further down.

| Function | Pipeline calls |
|---|---|
| `simulate(camera, attitude, generation, **options)` | `generate(config, camera)`, where `config` is `generation` with `options` and `attitude` applied |
| `solve(image, camera, ...)` | `run_image(image, camera, centroid=..., star_id=..., attitude=...)`, on the PNG of a `Shot` or result, or on your path or array. A result's truth is then used to score the answer in Python. |
| `evaluate(...)` | `run_generated_many(...)` once per method and setting, so one `lost pipeline` per image |

`solve` and `evaluate` use `DatabaseConfig.for_camera(...)` as the star-ID database, so
`database(...)` runs on first use. The check against the sky (`check_attitude`) runs no LOST
command: it reads `bright-star-catalog.tsv` and the result's centroids in Python.

## Raw layer (`lost_api.raw`)

`raw.run(args)` runs `lost ARGS` exactly as given, with `LOST_BSC_PATH` set to the catalog.
`raw.help(command)` runs `lost COMMAND --help`. `raw.binary()` and `raw.read_output()` run nothing.

## Pipeline layer (`lost_api.pipeline`, or `lost_api`)

### `database(config)` / `build_database(config, path)`

```
lost database [DatabaseConfig flags] --output TEMP
```

`TEMP` is a hidden file next to the final path, renamed to it once complete. `database()` writes
into the runner's `cache_dir` (`databases/`) and reuses the file next time.

### `generate(generation, camera)`

```
lost pipeline [Camera flags] --generate 1 [GenerationConfig flags] [ComparisonConfig flags]
  --plot-raw-input DIR/raw_input.png
  --print-input-centroids DIR/input_centroids.txt
  --print-expected-centroids DIR/expected_centroids.txt
  --print-expected-attitude DIR/expected_attitude.txt
```

`plots=True` adds `--plot-input DIR/input.png --plot-expected DIR/expected.png`, unless
`centroids_only=True` (no pixels to plot).
With `centroids_only=True`, `--plot-raw-input` is left out.

### `run_generated(generation, camera, centroid, star_id, attitude, comparison)`

The `generate` command, plus the flags for each stage you pass and their outputs:

| Stage passed | Added flags |
|---|---|
| `centroid` | `[CentroidConfig flags] --print-actual-centroids DIR/actual_centroids.txt --compare-centroids DIR/compare_centroids.txt` |
| `star_id` | `--database DB [StarIdConfig flags] --print-actual-centroids DIR/actual_centroids.txt --compare-star-ids DIR/compare_star_ids.txt` |
| `attitude` | `[AttitudeConfig flags] --print-attitude DIR/attitude.txt --compare-attitudes DIR/compare_attitudes.txt` |
| any stage | `--print-speed DIR/speed.txt` |

With `plots=True` and a `centroid` or `star_id` stage, it also adds
`--plot-output DIR/output.png --plot-centroid-indices DIR/centroid_indices.png`.

### `run_image(image, camera, centroid, star_id, attitude)` and `identify(...)`

```
lost pipeline --png IMAGE [Camera flags] [stage flags]
  --print-actual-centroids DIR/actual_centroids.txt
  --print-attitude DIR/attitude.txt          (with attitude)
  --print-speed DIR/speed.txt
```

There are no `--compare-*` or `expected` outputs, since a real image has no known truth. Arrays
and `GrayImage`s are first saved as `DIR/input_image.png`. `plots=True` adds `--plot-output` and
`--plot-centroid-indices`. `identify` is `run_image` with all three stages.

### `run_generated_many(generations, ...)`

Runs the `run_generated` command once per config. With `output_dir`, each image gets its own
`DIR/image_0000`, `DIR/image_0001`, and so on; without it, each gets a temporary folder.

### `run_generated_batch(num_images, generation, ...)`

```
lost pipeline [Camera flags] --generate NUM_IMAGES [GenerationConfig flags] [stage flags]
  [ComparisonConfig flags]
  --print-input-centroids DIR/input_centroids.txt
  --print-expected-centroids DIR/expected_centroids.txt
  --print-actual-centroids DIR/actual_centroids.txt     (with centroid or star_id)
  --compare-centroids / --compare-star-ids / --compare-attitudes   (per stage)
  --print-speed DIR/speed.txt                           (with any stage)
```

With more than one image, LOST prints only averages and totals, so no per-image data comes back.

## Config fields and their flags

Every flag is always passed with its value, except fields set to `None`, which are left out so
LOST uses its own default. True/false values are passed as one argument, `--flag=true` or
`--flag=false`. `--kvector` and `--tetra` are the exception: LOST accepts them only bare, so they
are passed as `--kvector` when true and left out when false. Options of a database section are
only passed when that section is on.

### Camera

| Field | Flag |
|---|---|
| `fov_deg` | `--fov` |
| `focal_length_mm` | `--focal-length` |
| `pixel_size_um` | `--pixel-size` |

### GenerationConfig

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

| File | Parsed into |
|---|---|
| `raw_input.png` | `image_path`, `load_image()` |
| `input_centroids.txt` | `input_centroids` |
| `expected_centroids.txt` | `expected_centroids` |
| `expected_attitude.txt` | `expected_attitude` |
| `actual_centroids.txt` | `actual_centroids`, `identified_stars` |
| `attitude.txt` | `attitude` |
| `compare_centroids.txt` | `centroid_comparison` |
| `compare_star_ids.txt` | `star_id_comparison` |
| `compare_attitudes.txt` | `attitude_comparison` |
| `speed.txt` | `timing` |
| other `.png` files | `plots` |

All values from the text files are also in `metrics`.
