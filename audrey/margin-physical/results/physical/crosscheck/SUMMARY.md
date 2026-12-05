# Physics cross-check: beam checker vs 2D FEA

68 valid designs, 5 in-plane load cases each (340 verdicts). The sideways tug is out-of-plane and keeps the beam verdict.

- Same pass/fail: **299 / 340**
- Beam passes, FEA fails (checker too lenient): **41**
- FEA passes, beam fails (checker too strict): **0**

| Family | Designs | Median FEA/beam tip deflection | Median beam SF / FEA SF (nominal) | Beam nominal pass | FEA nominal pass | Beam survival = 100% | FEA survival = 100% |
|---|---:|---:|---:|---:|---:|---:|---:|
| reference | 2 | 1.25x | 1.35x | 2 | 2 | 1 | 1 |
| flat plate | 24 | 1.02x | 0.94x | 19 | 19 | 0 | 0 |
| tapered gusset | 18 | 1.11x | 1.24x | 18 | 18 | 6 | 6 |
| L-bracket, sharp inside corner | 9 | 1.08x | 1.41x | 1 | 0 | 0 | 0 |
| two arms joined only at the tip | 9 | 56.22x | 11.16x | 9 | 0 | 0 | 0 |
| arm + diagonal strut | 6 | 1.14x | 1.04x | 6 | 6 | 0 | 0 |

## Lightest design by selection rule

| Rule | Design | Mass (g) | Beam survival | FEA survival |
|---|---|---:|---:|---:|
| passes the brief (beam nominal) | `slotted_t4_w4` | 10.5 | 20% | 0% |
| passes the brief (FEA nominal) | `truss_t6_w4` | 19.5 | 60% | 40% |
| survives every unseen case (beam) | `taper_r60_t10_w14` | 125.0 | 100% | 100% |
| survives every unseen case (FEA) | `taper_r60_t10_w14` | 125.0 | 100% | 100% |

## Disagreements where the beam checker is too lenient

- `lbracket_a24_w14`: nominal (nominal SF beam 7.31 vs FEA 4.68; tip deflection beam 1.928 mm vs FEA 2.1316 mm)
- `slotted_t4_w4`: nominal, mid2x (nominal SF beam 4.28 vs FEA 0.3; tip deflection beam 1.487 mm vs FEA 190.5917 mm)
- `slotted_t4_w6`: nominal, lean2x, mid2x, hot40 (nominal SF beam 6.42 vs FEA 0.45; tip deflection beam 0.991 mm vs FEA 127.0611 mm)
- `slotted_t4_w10`: nominal, lean2x, mid2x, hot40 (nominal SF beam 10.7 vs FEA 0.75; tip deflection beam 0.595 mm vs FEA 76.2367 mm)
- `slotted_t6_w4`: nominal, mid2x, hot40 (nominal SF beam 5.98 vs FEA 0.54; tip deflection beam 1.064 mm vs FEA 59.7936 mm)
- `slotted_t6_w6`: nominal, lean2x, mid2x, hot40 (nominal SF beam 8.98 vs FEA 0.8; tip deflection beam 0.709 mm vs FEA 39.8624 mm)
- `slotted_t6_w10`: nominal, lean2x, lean4x, mid2x, hot40 (nominal SF beam 14.96 vs FEA 1.34; tip deflection beam 0.425 mm vs FEA 23.9174 mm)
- `slotted_t8_w4`: nominal, lean2x, mid2x, hot40 (nominal SF beam 7.43 vs FEA 0.81; tip deflection beam 0.857 mm vs FEA 26.7528 mm)
- `slotted_t8_w6`: nominal, lean2x, mid2x, hot40 (nominal SF beam 11.14 vs FEA 1.21; tip deflection beam 0.571 mm vs FEA 17.8352 mm)
- `slotted_t8_w10`: nominal, lean2x, lean4x, mid2x, hot40 (nominal SF beam 18.57 vs FEA 2.02; tip deflection beam 0.343 mm vs FEA 10.7011 mm)
- `truss_t6_w4`: mid2x (nominal SF beam 8.16 vs FEA 8.2; tip deflection beam 0.749 mm vs FEA 0.8296 mm)
- `truss_t6_w8`: mid2x (nominal SF beam 16.32 vs FEA 16.41; tip deflection beam 0.375 mm vs FEA 0.4148 mm)
- `truss_t8_w4`: mid2x (nominal SF beam 10.88 vs FEA 10.5; tip deflection beam 0.574 mm vs FEA 0.6533 mm)
- `truss_t10_w4`: lean4x, mid2x (nominal SF beam 13.59 vs FEA 12.56; tip deflection beam 0.464 mm vs FEA 0.5479 mm)
