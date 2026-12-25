"""Check of the model without radiation against a real chip: distance-3 error per cycle of Google's Willow (arXiv:2408.13687).

Component errors are the ones published in Table S4 of that paper. CZ adds up gate, crosstalk and leakage errors.
"""
import numpy as np
import pymatching
import stim

CZ, ONE_QUBIT, READOUT, RESET, IDLE = 2.8e-3 + 5.5e-4 + 2.0e-4, 6.2e-4, 0.8e-2, 1.5e-3, 0.9e-2
T1, CYCLE = 68, 1.1  # us, mean values in the paper


def run_error(idle, rounds, basis, shots=400_000):
    base = stim.Circuit.generated(f"surface_code:rotated_memory_{basis}", distance=3, rounds=rounds, after_clifford_depolarization=CZ,
                                  before_measure_flip_probability=READOUT, after_reset_flip_probability=RESET, before_round_data_depolarization=0.5)
    c, last = stim.Circuit(), None
    for i in base.flattened():
        c.append("DEPOLARIZE1", i.targets_copy(), ONE_QUBIT if last == "H" else idle) if i.name == "DEPOLARIZE1" else c.append(i)
        last = i.name
    det, obs = c.compile_detector_sampler(seed=3).sample(shots, separate_observables=True)
    return float((pymatching.Matching(c.detector_error_model(decompose_errors=True)).decode_batch(det) != obs).any(1).mean())


def per_cycle(idle):
    f = lambda rounds, b: np.log(1 - 2 * run_error(idle, rounds, b))  # noqa: E731
    return 100 * np.mean([0.5 * (1 - np.exp((f(25, b) - f(5, b)) / 20)) for b in "zx"])


if __name__ == "__main__":
    from_t1 = 0.75 * (1 - np.exp(-CYCLE / T1))
    print(f"Idle error of a data qubit per cycle: {100 * from_t1:.2f} % from T1 alone, {100 * IDLE:.2f} % published")
    print(f"Logical error per cycle, all errors as published: {per_cycle(IDLE):.2f} %")
    print(f"Logical error per cycle, idle error from T1 alone (as in material_errors.py): {per_cycle(from_t1):.2f} %")
    print("Measured by Google at distance 3: 0.71 % (matching decoder), 0.65 % (neural network decoder)")
