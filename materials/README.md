# Twenty published chip materials under more radiation

This folder holds everything behind the [interactive demo](https://wilmergaspar.github.io/qec-radiation-space/): the data, the code and the limits. It uses published data only.

**Status: first version.** This is an exploratory simulation. It is not a measurement, a prediction for a real chip or an engineering tool.

> **Correction (26 December 2026).** The gate errors of the reference chip (0.09 % and 0.5 %) are average gate errors from randomized benchmarking. Earlier versions used them directly as the probability of a Pauli error, which is what Stim needs, so the results were too optimistic. They are now converted: 0.135 % (3/2 of the average error, one qubit) and 0.625 % (5/4, two qubits). On the ground, the errors rise by 0.5 to 2.5 per 100 runs (tantalum on silicon: 7.2 → 8.9). At 100 times the impacts with slow recovery, they rise by 0.3 to 1.1 (31.7 → 32.7). The order of the 20 devices does not change.

| File | What it is |
|---|---|
| `materials.csv` | Input: 20 published devices, with quality factor Q (mean, lowest and highest qubit), number of qubits, lab and source. |
| `material_errors.py` | The calculation. Writes the results and refreshes the numbers in `../docs/index.html`. |
| `results.csv`, `results.json` | Output: errors and ranges for every material. |
| `check_willow.py` | The check without radiation against a real chip. |
| `check_impact.py` | The check of one real impact on a real chip. Needs a public 315 MB file from Google. |
| `recovery_times.csv` | How long published chips take to recover from a hit, with the exact quotes. |

```bash
python materials/material_errors.py
```

```bash
python materials/check_willow.py
```

```bash
python materials/check_impact.py google_qec3v5_experiment_data.zip
```

They take about 35, 10 and 15 seconds on 4 cores. The seeds are fixed. The file for the last one is at [doi.org/10.5281/zenodo.6804040](https://doi.org/10.5281/zenodo.6804040) (CC BY 4.0).

## The calculation

1. **Lifetime.** T1 = Q / (2π·f), with f = 4.7 GHz for every material.
2. **Chip.** Surface code with 17 qubits (distance 3), 10 rounds of 1.1 µs, memory Z, simulated with Stim and decoded with PyMatching.
3. **Waiting error of each data qubit, per round.** a = 1 − exp(−1.1 µs / T1) and b = 1 − exp(−1.1 µs / T2). Pauli channel: p(X) = p(Y) = a/4, p(Z) = b/2 − a/4.
4. **Readout.** The published error, plus the decay of the measured qubit during 0.5 µs.
5. **Impacts.** 1/T1' = 1/T1 + Σ exp(−t/τ) / 1 µs, for all 17 qubits at once. Impacts arrive at random, and their effects add up. The error is averaged over time.

| Value | Used | Where it comes from |
|---|---|---|
| Errors: 1 qubit, CZ, readout | 0.135 %, 0.625 %, 3 % | Published medians of one 20-qubit chip, [arXiv:2408.12433](https://arxiv.org/abs/2408.12433). The paper gives average gate errors of 0.09 % and 0.5 %; here they are converted to Pauli errors (× 3/2 and × 5/4) |
| Round time | 1.1 µs | [arXiv:2408.13687](https://arxiv.org/abs/2408.13687) |
| T2 | equal to T1 | Assumption |
| Impacts, slow recovery | 1 every 10 s, τ = 25 ms, T1 down to 1 µs (the largest impacts) | [arXiv:2104.05219](https://arxiv.org/abs/2104.05219) |
| Impacts, fast recovery | same impacts, τ = 0.13 ms | Slowest of three chips with niobium or tantalum next to the junction, see below |
| Impacts, protected (gap engineering, [arXiv:2402.15644](https://arxiv.org/abs/2402.15644)) | 1 per hour, τ = 0.4 ms, T1 down to 1 µs | [arXiv:2408.13687](https://arxiv.org/abs/2408.13687); the peak is assumed |
| Phase-error bursts that remain when protected | 1 every 71 s, 3 ms, 50 % error | [arXiv:2506.18228](https://arxiv.org/abs/2506.18228) reports about 1 ms; used as a limit, only in the top of the range |
| Radiation ×3 to ×1000 | scenario | For a guide, see "How much radiation is there in space" |

## Ranges

- **Impacts:** every result has a range. It covers impacts that last 4 times more, 4 times less, or are 10 times weaker.
- **Qubits:** `results.csv` gives the spread between the best and the worst qubit of each paper, when the paper lists them.
- **T2:** with T2 = 0.5 T1 and memory X, tantalum on silicon goes from 8.8 % to 10.4 %, and bare niobium from 18.8 % to 28.9 % (`checks` in `results.json`).

## Recovery time matters most

Published recovery times go from 13 µs to 25 ms, a factor of about 2,000 (`recovery_times.csv`). This is what tantalum on silicon would do with each one, at 100 times the impacts on the ground:

| Recovery time | Measured on | Errors per 100 runs |
|---|---|---|
| 21 µs | tantalum next to the junction, sapphire, [arXiv:2402.04245](https://arxiv.org/abs/2402.04245) | 8.6 |
| 130 µs | niobium, silicon, [arXiv:2012.06029](https://arxiv.org/abs/2012.06029) | 8.8 |
| 0.7 ms | aluminum, [arXiv:2505.08104](https://arxiv.org/abs/2505.08104) and [arXiv:2402.03208](https://arxiv.org/abs/2402.03208) | 9.6 |
| 6 ms | aluminum, slow junction orientation, [arXiv:2402.03208](https://arxiv.org/abs/2402.03208) | 16.4 |
| 25 ms | aluminum, [arXiv:2104.05219](https://arxiv.org/abs/2104.05219) | 32.7 |

The three chips with niobium or tantalum next to the aluminum junction recovered in 13 to 130 µs. The all-aluminum chips took 0.7 to 25 ms, except one with a gap-engineered junction that recovered in about 0.1 ms ([arXiv:2603.13460](https://arxiv.org/abs/2603.13460)). Two of the papers point to the contact between the two metals ([arXiv:2602.23544](https://arxiv.org/abs/2602.23544), [arXiv:2402.04245](https://arxiv.org/abs/2402.04245)). **This is a pattern in a few chips, not a proof:** they also differ in size, design and mounting.

An earlier version of this folder used 25 ms for every chip without protection. That was too narrow.

## How much radiation is there in space

The Planck satellite measured about 4.5 particles per second and cm² behind its own shielding, at the L2 point ([arXiv:1303.5071](https://arxiv.org/abs/1303.5071)). Chips on the ground recorded 0.035 to 0.1 hits per second and cm²: [arXiv:2104.05219](https://arxiv.org/abs/2104.05219) (1 every 10 s on 1 cm²), [arXiv:2402.03208](https://arxiv.org/abs/2402.03208) (1 every 101 s on 0.25 cm²), [arXiv:2402.04245](https://arxiv.org/abs/2402.04245) (1 every 12.7 s on 2.25 cm²) and [arXiv:2012.06029](https://arxiv.org/abs/2012.06029) (0.02 per second on 0.39 cm², inferred). So L2 would mean about 45 to 130 times more hits, if every particle counts as one hit of the same strength. It changes with solar activity and shielding, and it says nothing about low Earth orbit.

## Check against a real chip, without radiation

With the component errors that Google published for Willow, the model gives **0.57 %** logical error per round at distance 3. With the waiting error taken from T1 alone, as in this folder, it gives **0.74 %**. Google measured **0.71 %** with a matching decoder and 0.65 % with a neural network.

The value from T1 alone is close partly because two effects compensate: it overestimates the waiting error (1.20 % against 0.90 % published), and the model leaves out some correlated errors. 

## Check against one real impact

Google published the data of a 25-qubit repetition code that was hit once by a high-energy event ([arXiv:2207.06431](https://arxiv.org/abs/2207.06431)). `check_impact.py` reads the strength of the impact from how many detectors fired in each run, and uses the formulas above to predict how many runs fail.

| | Logical errors during the impact |
|---|---|
| Predicted, every qubit hit at once | **32** |
| Chip, same decoder | **30** |
| Chip, better decoder | 31 |
| Predicted, only half of the chip hit | 0 |

- **What it supports:** the step from extra decay to logical errors, and the assumption that a large impact hits all the qubits at once.
- **What it does not check:** how long impacts last, how often they come, other materials or gap engineering. It is one impact on one chip, and its strength comes from the same runs.
- **A warning about our slow case:** this impact was weaker than the one we use. At its strongest it limited T1 to about 1.8 µs, and it faded faster at first. With its shape, tantalum on silicon at 100 times the impacts would give about 17 to 27 errors per 100 runs instead of 33. The time between runs is not published; we tried 46 to 120 µs.

## Limits (read before quoting)

- **The order of the materials comes from their published lifetimes, not from the simulation.** It says nothing on its own about which material resists radiation better.
- **T1 is not a property of the metal alone.** It also depends on the design, the interfaces and the fabrication. This compares published devices.
- **The page lets you choose the recovery time because it is not known for most of these 20 chips.** Impacts are otherwise the same for every metal and base. Real chips differ. For example, [arXiv:2602.06202](https://arxiv.org/abs/2602.06202) models phonons that live about three times longer in sapphire than in silicon at one frequency.
- **No spread in space.** A real impact starts at one point and spreads.
- **The decoder does not know that an impact is happening.**
- **Do not read small differences.** The matching decoder changes its choices at some lifetimes, which adds steps of up to about 1 error per 100 runs to the curve.
- **Some decay is counted twice.** The published gate errors already include the decay of the reference chip during its gates, and the waiting error is added on top. This makes the results somewhat pessimistic.
- **Aluminum on silicon** uses films of 300 nm or more, without the two qubits that the paper excludes and without qubits limited by the Purcell effect.

## Related work

- Baity et al., [arXiv:2602.06202](https://arxiv.org/abs/2602.06202): from a particle impact to the logical error of a 17-qubit surface code, with chip design changes.
- Cogitan, [radchain](https://github.com/Cogitan/radchain): open simulation from a particle strike to logical errors.
- Vallero et al., [arXiv:2506.16834](https://arxiv.org/abs/2506.16834): detecting radiation events in simulated surface codes.
- Vallero et al., [arXiv:2407.10841](https://arxiv.org/abs/2407.10841) and [arXiv:2609.05226](https://arxiv.org/abs/2609.05226): surface codes under simulated radiation, and phonon barriers in the substrate.
- C2QA Materials Explorer, [arXiv:2606.27384](https://arxiv.org/abs/2606.27384): a public database of materials for superconducting qubits.

Those works model the radiation physics or the materials in more detail. This folder puts many published materials side by side, with radiation and logical error, in a page that anyone can try.
