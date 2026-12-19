"""IQM Garnet model helpers: the native Surface-17 circuit with per-qubit noise added by Deltakit.

Copied from surface17-qpac/deltakit_proto/garnet_deltakit.py (only the parts this repository needs).
https://github.com/WilmerGaspar/surface17-qpac

Licensed under the Apache License, Version 2.0.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pymatching
import stim
import deltakit_stim
from deltakit.circuit import Circuit, GateLayer, NoiseLayer
from deltakit.circuit.gates import CZ, H, MRZ, MZ, RZ
from deltakit.explorer.qpu import QPU, NativeGateSetAndTimes

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from native_circuit import native_moments  # noqa: E402
from calibrated_noise import CalibratedPhysicalNoise, _idle_pauli_probabilities  # noqa: E402

CAL = json.loads((HERE / "garnet_calibration.json").read_text())
GT = CAL["gate_times"]
GATE_TIMES = {H: GT["one_qubit"], CZ: GT["two_qubit"], MZ: GT["measurement"],
              MRZ: GT["measurement"], RZ: GT["reset"]}
NATIVE = NativeGateSetAndTimes(
    one_qubit_gates={H: GT["one_qubit"]},
    two_qubit_gates={CZ: GT["two_qubit"]},
    reset_gates={RZ: GT["reset"]},
    measurement_gates={MZ: GT["measurement"], MRZ: GT["measurement"]},
)


# ------------------------------------------------------------------ circuits
def noiseless_native_circuit(rounds: int) -> stim.Circuit:
    """The native gate sequence (no noise), one TICK per layer, coordinates dropped."""
    c = stim.Circuit()
    for mom in native_moments(rounds):
        for name, qs in mom:
            if name == "ANN":
                if qs.name != "QUBIT_COORDS":
                    c.append(qs)
            else:
                c.append(name, list(qs))
        c.append("TICK")
    return c


def placement(i: int) -> dict[int, str]:
    return {int(k): v for k, v in CAL["surface17_placements"][i].items()}


def models(place: dict[int, str]) -> dict[str, object]:
    """Deltakit's uniform PhysicalNoise (chip average) and the per-qubit CalibratedPhysicalNoise."""
    used = list(place.values())
    mean = lambda key: float(np.mean([CAL[key][q] for q in used]))  # noqa: E731
    used_pairs = [v for k, v in CAL["p_2_qubit_gate_error"].items()
                  if set(k.split("-")) <= set(used)]
    uniform = PhysicalNoise(t1=mean("t1"), t2=mean("t2"), p_1_qubit_gate_error=mean("p_1_qubit_gate_error"),
                            p_2_qubit_gate_error=float(np.mean(used_pairs)),
                            p_readout_flip=mean("p_readout_flip"))
    calibrated = CalibratedPhysicalNoise.from_calibration(
        CAL, qubit_map=place, gate_times=GATE_TIMES, decay_during_gates=True)
    calibrated_no_gate_decay = CalibratedPhysicalNoise.from_calibration(CAL, qubit_map=place)
    return {"uniform PhysicalNoise (chip average)": uniform,
            "CalibratedPhysicalNoise (per qubit)": calibrated_no_gate_decay,
            "CalibratedPhysicalNoise + decay during gates": calibrated}


def noisy_stim(model, rounds: int, final_wait: float = 0.0) -> stim.Circuit:
    circ = Circuit.from_stim_circuit(deltakit_stim.Circuit(str(noiseless_native_circuit(rounds))))
    noisy = QPU(circ.qubits, NATIVE, model).add_noise_to_circuit(circ)
    if final_wait > 0:
        noisy = _insert_wait_before_final_measurement(noisy, model, final_wait)
    return stim.Circuit(str(noisy.as_stim_circuit()))


def _insert_wait_before_final_measurement(circ: Circuit, model, wait: float) -> Circuit:
    """Explicit delay: every qubit idles for ``wait`` seconds before the last MZ layer."""
    layers = list(circ.layers)
    idx = max(i for i, layer in enumerate(layers)
              if isinstance(layer, GateLayer) and any(isinstance(g, MZ) for g in layer.gates))
    if isinstance(model, CalibratedPhysicalNoise):
        chans = [model.idle_pauli_channel(q, wait) for q in sorted(circ.qubits, key=lambda q: q.unique_identifier)]
    else:  # PhysicalNoise: same formula with its single T1/T2
        from deltakit.circuit.noise_channels import PauliChannel1
        chans = [PauliChannel1(q, *_idle_pauli_probabilities(wait, model.t1, model.t2))
                 for q in sorted(circ.qubits, key=lambda q: q.unique_identifier)]
    layers.insert(idx, NoiseLayer(chans))
    return Circuit(layers, circ.iterations)


# ------------------------------------------------------------------ simulation
def logical_error(circ: stim.Circuit, shots: int, seed: int = 7) -> tuple[float, float]:
    m = pymatching.Matching.from_detector_error_model(circ.detector_error_model(decompose_errors=True))
    det, obs = circ.compile_detector_sampler(seed=seed).sample(shots, separate_observables=True)
    p = float(np.mean(np.any(m.decode_batch(det) != obs, axis=1)))
    return p, float(np.sqrt(p * (1 - p) / shots))


def per_round(p: float, r: int) -> float:
    x = max(0.0, 1 - 2 * p)
    return 0.5 * (1 - x ** (1 / r))

