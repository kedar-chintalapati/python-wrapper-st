"""The three layers, and passing objects between them."""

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
