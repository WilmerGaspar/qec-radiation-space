# Twenty published chip materials under more radiation

This folder holds everything behind the [interactive demo](https://wilmergaspar.github.io/qec-radiation-space/): the data, the code and the limits. It uses published data only.

**Status: first version.** This is an exploratory simulation. It is not a measurement, a prediction for a real chip or an engineering tool.

| File | What it is |
|---|---|
| `materials.csv` | Input: 20 published devices, with quality factor Q (mean, lowest and highest qubit), number of qubits, lab and source. |
| `material_errors.py` | The calculation. Writes the results and refreshes the numbers in `../docs/index.html`. |
| `results.csv`, `results.json` | Output: errors and ranges for every material. |
| `check_willow.py` | The check without radiation against a real chip. |

```bash
python materials/material_errors.py
```

```bash
python materials/check_willow.py
```

They take about 35 and 10 seconds on 4 cores. The seeds are fixed.

## The calculation

1. **Lifetime.** T1 = Q / (2π·f), with f = 4.7 GHz for every material.
2. **Chip.** Surface code with 17 qubits (distance 3), 10 rounds of 1.1 µs, memory Z, simulated with Stim and decoded with PyMatching.
3. **Waiting error of each data qubit, per round.** a = 1 − exp(−1.1 µs / T1) and b = 1 − exp(−1.1 µs / T2). Pauli channel: p(X) = p(Y) = a/4, p(Z) = b/2 − a/4.
4. **Readout.** The published error, plus the decay of the measured qubit during 0.5 µs.
5. **Impacts.** 1/T1' = 1/T1 + Σ exp(−t/τ) / 1 µs, for all 17 qubits at once. Impacts arrive at random, and their effects add up. The error is averaged over time.

| Value | Used | Where it comes from |
|---|---|---|
| Errors: 1 qubit, CZ, readout | 0.09 %, 0.5 %, 3 % | Published medians of one 20-qubit chip, [arXiv:2408.12433](https://arxiv.org/abs/2408.12433) |
| Round time | 1.1 µs | [arXiv:2408.13687](https://arxiv.org/abs/2408.13687) |
| T2 | equal to T1 | Assumption |
| Impacts, no protection | 1 every 10 s, τ = 25 ms, T1 down to 1 µs | [arXiv:2104.05219](https://arxiv.org/abs/2104.05219) |
| Impacts, some protection | same impacts, τ 10 times shorter | Assumption, after [arXiv:2603.13460](https://arxiv.org/abs/2603.13460) |
| Impacts, strong protection (gap engineering, [arXiv:2402.15644](https://arxiv.org/abs/2402.15644)) | 1 per hour, τ = 0.4 ms, T1 down to 1 µs | [arXiv:2408.13687](https://arxiv.org/abs/2408.13687); the peak is assumed |
| Phase-error bursts that remain with strong protection | 1 every 71 s, 3 ms, 50 % error | [arXiv:2506.18228](https://arxiv.org/abs/2506.18228) reports about 1 ms; used as a limit, only in the top of the range |
| Radiation ×3 to ×1000 | scenario | Not an orbit |

## Ranges

- **Impacts:** every result has a range. It covers impacts that last 3 times more, 3 times less, or are 10 times weaker.
- **Qubits:** `results.csv` gives the spread between the best and the worst qubit of each paper, when the paper lists them.
- **T2:** with T2 = 0.5 T1 and memory X, tantalum on silicon goes from 7.3 % to 8.6 %, and bare niobium from 16.7 % to 27.0 % (`checks` in `results.json`).

## Check against a real chip, without radiation

With the component errors that Google published for Willow, the model gives **0.57 %** logical error per round at distance 3. With the waiting error taken from T1 alone, as in this folder, it gives **0.74 %**. Google measured **0.71 %** with a matching decoder and 0.65 % with a neural network.

The value from T1 alone is close partly because two effects compensate: it overestimates the waiting error (1.20 % against 0.90 % published), and the model leaves out some correlated errors. **The radiation part has not been checked against a chip.**

## Limits (read before quoting)

- **The order of the materials comes from their published lifetimes, not from the simulation.** It says nothing on its own about which material resists radiation better.
- **T1 is not a property of the metal alone.** It also depends on the design, the interfaces and the fabrication. This compares published devices.
- **The same impacts are assumed for every metal and base.** Real chips differ. For example, [arXiv:2602.06202](https://arxiv.org/abs/2602.06202) models phonons that live about three times longer in sapphire than in silicon at one frequency.
- **No spread in space.** A real impact starts at one point and spreads.
- **The decoder does not know that an impact is happening.**
- **Aluminum on silicon** uses films of 300 nm or more, without the two qubits that the paper excludes and without qubits limited by the Purcell effect.

## Related work

- Baity et al., [arXiv:2602.06202](https://arxiv.org/abs/2602.06202): from a particle impact to the logical error of a 17-qubit surface code, with chip design changes.
- Cogitan, [radchain](https://github.com/Cogitan/radchain): open simulation from a particle strike to logical errors.
- Vallero et al., [arXiv:2506.16834](https://arxiv.org/abs/2506.16834): detecting radiation events in simulated surface codes.
- C2QA Materials Explorer, [arXiv:2606.27384](https://arxiv.org/abs/2606.27384): a public database of materials for superconducting qubits.

Those works model the radiation physics or the materials in more detail. This folder puts many published materials side by side, with radiation and logical error, in a page that anyone can try.
