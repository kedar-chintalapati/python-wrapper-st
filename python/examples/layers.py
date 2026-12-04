"""The three layers, and passing objects between them."""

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
