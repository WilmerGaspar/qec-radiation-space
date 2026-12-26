"""Logical error of Surface-17 for 20 published materials under more radiation. Public data only; see README.md in this folder.

Reads materials.csv. Writes results.json and results.csv, and refreshes the numbers in ../docs/index.html.
"""
import csv
import json
import os
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pymatching
import stim

HERE = Path(__file__).resolve().parent
FREQ = 4.7e9  # Hz, common frequency used to turn Q into T1
ROUNDS, CYCLE = 10, 1.1  # cycle in us, arXiv:2408.13687
READOUT = 0.5  # us that an ancilla waits before and during its readout (assumption)
# 1-qubit, CZ, readout; arXiv:2408.12433 medians, and 5 times lower. The paper gives average gate errors r = 1 - fidelity
# (randomized benchmarking); Stim needs the probability of a Pauli error, which is 3/2 r (1 qubit) and 5/4 r (2 qubits).
CHIPS = {"published": (1.5 * 9e-4, 1.25 * 5e-3, 3e-2), "better": (1.5 * 1.8e-4, 1.25 * 1e-3, 6e-3)}
GRID = [.15, .25, .4, .7, 1, 1.5, 2.2, 3.2, 5, 8, 12, 18, 27, 40, 60, 85, 120, 170, 250, 360, 520, 800, 1200]  # T1, us
CASES = {"slow": (1 / 10, 25e-3), "fast": (1 / 10, 1.3e-4), "protected": (1 / 3600, 4e-4)}  # impacts per second, recovery time in s; see recovery_times.csv
MULT = [1, 3, 10, 30, 100, 300, 1000]
VARIANTS = [(1, 1.0), (4, 1.0), (1 / 4, 1.0), (1, 0.1)]  # recovery time factor, impact strength factor; the first is the nominal case
PHASE_RATE, PHASE_TIME = 1 / 71, 3e-3  # phase-error bursts left with gap engineering, arXiv:2506.18228 (about 1 ms; 3 ms used as a limit)


def circuit(t1, chip="published", basis="z", t2_ratio=1.0):
    p1, p2, readout = CHIPS[chip]
    a, b = 1 - np.exp(-CYCLE / t1), 1 - np.exp(-CYCLE / (t2_ratio * t1))
    idle = [a / 4, a / 4, max(0.0, b / 2 - a / 4)]
    flip = readout + 0.5 * (1 - np.exp(-READOUT / t1)) * (1 - 2 * readout)
    base = stim.Circuit.generated(f"surface_code:rotated_memory_{basis}", distance=3, rounds=ROUNDS, after_clifford_depolarization=p2,
                                  before_measure_flip_probability=flip, before_round_data_depolarization=0.5)
    out, last = stim.Circuit(), None
    for i in base.flattened():
        if i.name == "DEPOLARIZE1":  # after H: 1-qubit gate error; at the start of a round: decay of the data qubits
            out.append("DEPOLARIZE1", i.targets_copy(), p1) if last == "H" else out.append("PAULI_CHANNEL_1", i.targets_copy(), idle)
        else:
            out.append(i)
        last = i.name
    return out


def logical_error(t1, chip="published", basis="z", t2_ratio=1.0, shots=300_000, seed=1):
    c = circuit(t1, chip, basis, t2_ratio)
    det, obs = c.compile_detector_sampler(seed=seed).sample(shots, separate_observables=True)
    return float((pymatching.Matching(c.detector_error_model(decompose_errors=True)).decode_batch(det) != obs).any(1).mean())


def time_average(t1s, curve, rate, tau, strength, samples=150_000):
    """Mean error over time. During impacts 1/T1' = 1/T1 + strength * sum(exp(-t/tau)) / 1 us; impacts arrive at random."""
    error = lambda t: np.interp(np.log(t), np.log(GRID), curve)  # noqa: E731
    mean_impacts = rate * 14 * tau
    if mean_impacts < 0.05:  # rare impacts: exact integral of one impact
        t = np.linspace(0, 14 * tau, 40_001)
        g = strength * np.exp(-t / tau)
        return [float(error(t1) + rate * np.sum((error(1 / (1 / t1 + g)) - error(t1))[1:]) * (t[1] - t[0])) for t1 in t1s]
    rng = np.random.default_rng(1)
    n = rng.poisson(mean_impacts, samples)
    g = np.zeros(samples)
    np.add.at(g, np.repeat(np.arange(samples), n), strength * np.exp(-rng.uniform(0, 14 * tau, n.sum()) / tau))
    return [float(np.mean(error(1 / (1 / t1 + g)))) for t1 in t1s]


def _curve_point(a):
    return logical_error(*a[:2])


def _average(a):
    t1s, curve, case, mult, (longer, strength) = a
    rate, tau = CASES[case]
    return time_average(t1s, curve, rate * mult, tau * longer, strength)


def _check(a):
    name, args = a
    return name, logical_error(**args)


def main():
    rows = list(csv.DictReader(open(HERE / "materials.csv", encoding="utf-8")))
    t1_of = lambda q: float(q) * 1e6 / (2 * np.pi * FREQ) * 1e6  # noqa: E731
    t1s = [t1_of(r["q_mean_millions"]) for r in rows]
    ta = t1s[[r["source"] for r in rows].index("2503.14798")]
    checks = [(f"{n}, basis {b}, T2 = {x} T1", dict(t1=t, basis=b, t2_ratio=x)) for n, t in (("tantalum on silicon", ta), ("bare niobium", t1s[0])) for b in "zx" for x in (0.5, 1.0, 1.5)]
    with ProcessPoolExecutor() as ex:
        flat = list(ex.map(_curve_point, [(t, c) for c in CHIPS for t in GRID]))
        curves = {c: np.array(flat[i * len(GRID):(i + 1) * len(GRID)]) for i, c in enumerate(CHIPS)}
        jobs = [(chip, case, m, v) for chip in CHIPS for case in CASES for m in MULT for v in VARIANTS]
        avg = dict(zip(jobs, ex.map(_average, [(t1s, curves[c], k, m, v) for c, k, m, v in jobs])))
        checks = dict(ex.map(_check, checks))
    out = []
    for i, r in enumerate(rows):
        d = dict(material=r["material"], material_es=r["material_es"], base=r["base"], t1_us=round(t1s[i], 1), source=r["source"], radiation_sources=r["radiation_sources"].split())
        qs = [r["q_max_millions"], r["q_min_millions"]]
        d["ground_error_between_qubits"] = [round(100 * float(np.interp(np.log(t1_of(q)), np.log(GRID), curves["published"])), 2) for q in qs] if all(qs) else None
        for chip in CHIPS:
            d[chip] = {}
            for case in CASES:
                e = [[100 * avg[(chip, case, m, v)][i] for v in VARIANTS] for m in MULT]
                extra = [50 * min(1, m * PHASE_RATE * PHASE_TIME) if case == "protected" else 0 for m in MULT]
                d[chip][case] = dict(error=[round(x[0], 2) for x in e], low=[round(min(x), 2) for x in e], high=[round(min(50, max(x) + y), 2) for x, y in zip(e, extra)])
        out.append(d)
    out.sort(key=lambda d: d["published"]["slow"]["error"][0])
    json.dump(dict(rounds=ROUNDS, cycle_us=CYCLE, chips=CHIPS, radiation=MULT, error_unit="percent of runs", checks={k: round(100 * v, 2) for k, v in checks.items()}, materials=out), open(HERE / "results.json", "w"), ensure_ascii=False, indent=1)
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["material", "base", "T1 at 4.7 GHz (us)", "error on the ground (%)", "spread between qubits (%)", "x100 slow recovery (%)", "x100 slow recovery, range (%)", "x100 fast recovery (%)", "x100 fast recovery, range (%)", "x100 protected (%)", "x100 protected, range (%)", "source", "ionizing radiation measured in"])
        for d in out:
            p, k = d["published"], MULT.index(100)
            rng = lambda x: f"{x['low'][k]:.1f} to {x['high'][k]:.1f}"  # noqa: E731
            s = d["ground_error_between_qubits"]
            w.writerow([d["material"], d["base"], round(d["t1_us"]), f"{p['slow']['error'][0]:.1f}", f"{s[0]:.1f} to {s[1]:.1f}" if s else "not given", *(x for c in CASES for x in (f"{p[c]['error'][k]:.1f}", rng(p[c]))), "arXiv:" + d["source"], " ".join("arXiv:" + x for x in d["radiation_sources"]) or "none found"])
    page = HERE.parent / "docs" / "index.html"
    es = {"silicon": "silicio", "sapphire": "zafiro"}
    data = [dict(en=f"{d['material']} on {d['base']}", es=f"{d['material_es']} sobre {es[d['base']]}", src=d["source"], rad=d["radiation_sources"], e=[d["published"][c]["error"] for c in CASES],
                 r=[list(map(list, zip(d["published"][c]["low"], d["published"][c]["high"]))) for c in CASES]) for d in out]
    line = "const D=" + json.dumps(dict(mult=MULT, mat=data), ensure_ascii=False, separators=(",", ":")) + ";"
    page.write_text(re.sub(r"^const D=.*;$", lambda _: line, page.read_text(encoding="utf-8"), count=1, flags=re.M), encoding="utf-8")


if __name__ == "__main__":
    main()
