"""Check of the radiation step against one real impact on a Google chip (25-qubit repetition code, arXiv:2207.06431).

Data: https://doi.org/10.5281/zenodo.6804040 (CC BY 4.0, 315 MB). Download google_qec3v5_experiment_data.zip and run
    python materials/check_impact.py google_qec3v5_experiment_data.zip

The strength of the impact in each run is read from how many detectors fired. The formulas of material_errors.py then
predict how many runs end with a logical error, and that is compared with the errors of the chip.
"""
import os
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pymatching
import stim

CYCLE, READOUT = 0.921, 0.5  # us, published
RATES = [0, .01, .02, .03, .045, .06, .075, .09, .105, .12, .135, .15, .17, .19, .22, .25, .3, .35, .4, .5, .7, 1.0]  # extra decay, 1/us
HALF_RATES = [0, .05, .1, .2, .3, .5, .8, 1.5, 3, 8]
START, END = 57_740, 58_500  # runs around the impact that the data set describes


def with_impact(text, rate, half):
    """The noisy circuit published by Google plus the decay of an impact, on every qubit or on half of the chip."""
    base = stim.Circuit(text).flattened()
    hit = lambda q: [x for x in q if not half or x < 24]  # noqa: E731
    qubits = [t.value for i in base if i.name == "QUBIT_COORDS" for t in i.targets_copy()]
    ancillas = next({t.value for t in i.targets_copy()} for i in base if i.name == "M")
    data = hit([q for q in qubits if q not in ancillas])
    a, flip, out = 1 - np.exp(-CYCLE * rate), 0.5 * (1 - np.exp(-READOUT * rate)), stim.Circuit()
    for i in base:
        if i.name == "M" and rate:
            measured = [t.value for t in i.targets_copy()]
            out.append("X_ERROR", hit(measured), flip)
            if measured[0] in ancillas:
                out.append("PAULI_CHANNEL_1", data, [a / 4] * 3)
        out.append(i)
    return out


def point(a):
    text, dem, rate, half, seed = a
    det, obs = with_impact(text, rate, half).compile_detector_sampler(seed=seed).sample(12_000 if rate < .4 else 3_000, separate_observables=True)
    return det.mean(), (pymatching.Matching(stim.DetectorErrorModel(dem)).decode_batch(det) != obs).any(1).mean()


def main(path):
    z = zipfile.ZipFile(path)
    folder = next(n for n in z.namelist() if n.endswith("repetition_code_bZ_d25_r50_center_5_5/properties.yml")).rsplit("/", 1)[0] + "/"
    text, dem = (z.read(folder + f).decode() for f in ("circuit_noisy.stim", "circuit_detector_error_model.dem"))
    n = stim.Circuit(text).num_detectors
    raw = np.frombuffer(z.read(folder + "detection_events.b8"), np.uint8).reshape(-1, (n + 7) // 8)
    fired = np.unpackbits(raw, axis=1, bitorder="little")[:, :n].mean(1)
    bits = lambda f: np.array(z.read(folder + f).split(), int)  # noqa: E731
    wrong = {d: bits("obs_flips_actual.01") != bits(f"obs_flips_predicted_by_{d}.01") for d in ("pymatching", "correlated_matching")}
    with ProcessPoolExecutor() as ex:
        r = np.array(list(ex.map(point, [(text, dem, g, h, 100 + k) for h in (False, True) for k, g in enumerate(HALF_RATES if h else RATES)])))
    whole, half = r[:len(RATES)], r[len(RATES):]
    near = np.convolve(fired, np.ones(5) / 5, "same")[START:END]
    print(f"Runs: {len(fired)}. Detectors that fire: {100 * np.median(fired):.1f} % normally, {100 * near.max():.0f} % at the peak of the impact.")
    print(f"Logical errors in the whole experiment: {wrong['pymatching'].sum()} (PyMatching), {wrong['correlated_matching'].sum()} (correlated matching)")
    print(f"Logical errors during the impact, chip: {wrong['pymatching'][START:END].sum()} (PyMatching), {wrong['correlated_matching'][START:END].sum()} (correlated matching)")
    print(f"Logical errors during the impact, predicted: {np.interp(near, *whole.T).sum():.0f} if every qubit is hit, {np.interp(near, *half.T).sum():.0f} if only half of the chip is hit")
    extra = np.interp(near, whole[:, 0], RATES) - np.interp(np.median(fired), whole[:, 0], RATES)
    print(f"Strongest moment: T1 limited to {1 / extra.max():.1f} us")


if __name__ == "__main__":
    main(sys.argv[1])
