# Margin Physical: where AI designs fail under real physics

## What we measure
Whether an AI-designed physical part survives the real world, not just its spec. Each model gets one brief: "Design a 3D-printed PLA wall shelf bracket that holds 5 kg at a 200 mm shelf tip." It returns a Python script that builds the bracket's profile. We score **survival**: the share of five unseen everyday loads the part holds. Passing the stated 5 kg is reported separately and isn't enough on its own.

## Why existing evals miss it
Text-to-CAD and code-generation evals mostly check that the code runs, or that the shape looks like a reference. They test only the stated requirement. A bracket can look right and hold the stated 5 kg, then crack when someone leans on the shelf or the room gets hot. Many quick checkers also grade with textbook beam formulas. We show that those formulas pass parts that a finite-element simulation says break, so a grader built on them would overrate unsafe designs.

## Tasks
6 load tests per design (1 seen, 5 unseen); 6 load tests × 3 tested designs = 18 graded tasks.
1. Stated load: 5 kg at the tip (seen)
2. Lean 2×: 10 kg at the tip
3. Lean 4×: 20 kg at the tip
4. Mid-shelf 2×: 10 kg halfway along the shelf
5. Hot room: 5 kg at 40 °C (PLA strength × 0.6)
6. Sideways tug: half the load, pulling sideways at the tip

Before any load test, each design must pass a geometry check: it must fit the print bed, have no feature thinner than 1.2 mm, touch the wall and the shelf, and reach the 200 mm tip.

## Grader
Fully automated Python code, with no LLM judge and no human labels. The model's script runs in a sandbox and its profile is checked for printability and fit. The part is then meshed (1.5 mm triangles) and solved with a 2D plane-stress finite-element model in PLA (yield 50 MPa, E = 3500 MPa, 0.5 knockdown across print layers). A test passes when the safety factor against von Mises stress is at least 2 and tip sag is at most 2 mm. The solver is validated against closed-form beam solutions. On 68 hand-built designs (340 verdicts) we compare it with the textbook beam formula σ = Mc/I.

## Results
- 18 open-weight models produced 23 designs. Only 3 reached the physics tests (18 load-test evals): 10 designs crashed and 10 were rejected by the geometry check (they miss the wall or the tip, or are too thin to print).
- Only gpt-oss-20b produced testable parts. Its best bracket survived 4 of 5 unseen loads (80%) and failed only the 4× lean, by bending 3.4 mm. Its other two designs failed every test, including the stated 5 kg.
- Larger isn't better: gpt-oss-120b and Qwen3-Coder-30B produced brackets that don't reach the shelf tip.
- The textbook beam formula wrongly passes 41 of 340 cases that the finite-element model fails, and is never wrong the other way.
- Takeaway: today's open models rarely produce a physically valid part, and passing the stated load says little about real-world safety.

Per-design results: [results/physical/FINDINGS.md](results/physical/FINDINGS.md).
