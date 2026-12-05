# Margin Physical: findings

Generated from the saved results in `results/physical/`. One brief: a 3D-printed PLA wall shelf bracket that holds 5 kg at a 200 mm tip. Each design is graded by Python geometry checks, then a 2D plane-stress finite-element simulation under 6 load tests (1 stated, 5 unseen). A test passes when the safety factor is at least 2 and tip sag is at most 2 mm.

## Summary

- 16 models produced 21 designs. 3 reached the physics tests (18 load-test evals); 9 crashed (invalid code) and 9 were rejected by the geometry check.
- Only gpt-oss-20b produced testable parts. Its best design survived 4 of 5 unseen loads (80%) and failed only the 4× lean, by bending 3.37 mm. Its other two designs (identical scripts) failed every test, including the stated 5 kg.
- Passing the stated load does not mean a safe part: the one design that passed 5 kg still failed an unseen load.
- Textbook beam theory is not a safe grader: on 68 hand-built designs it passes 41 of 340 cases that the FEM simulation fails, and never the reverse.

## All physics evals

| Model · design | Stated 5 kg | Lean 2× | Lean 4× | Mid-shelf 2× | Hot 40 °C | Sideways tug | Unseen survival |
|---|---|---|---|---|---|---|---|
| openai_gpt-oss-20b · 1 | Pass (SF 16.31, 0.84 mm) | Pass (SF 8.15, 1.68 mm) | Fail (SF 4.08, 3.37 mm) | Pass (SF 16.38, 0.53 mm) | Pass (SF 9.78, 1.40 mm) | Pass (SF 10.22, 0.93 mm) | 80% |
| openai_gpt-oss-20b · 2 | Fail (SF 1.16, 3.96 mm) | Fail (SF 0.58, 7.92 mm) | Fail (SF 0.29, 15.84 mm) | Fail (SF 1.20, 3.50 mm) | Fail (SF 0.69, 6.60 mm) | Fail (SF 1.28, 7.03 mm) | 0% |
| openai_gpt-oss-20b · 3 | Fail (SF 1.16, 3.96 mm) | Fail (SF 0.58, 7.92 mm) | Fail (SF 0.29, 15.84 mm) | Fail (SF 1.20, 3.50 mm) | Fail (SF 0.69, 6.60 mm) | Fail (SF 1.28, 7.03 mm) | 0% |

## Every design

| Model | Sample | Outcome |
|---|---|---|
| Qwen_Qwen3-Coder-30B-A3B-Instruct | 1 | rejected: does not reach shelf tip (200 mm); missing bracket section at x = 30.5 mm (170 missing sections) |
| Qwen_Qwen3-Coder-30B-A3B-Instruct | 2 | rejected: does not reach shelf tip (200 mm); missing wall or shelf-seat contact; missing bracket section at x = 100.5 mm (100 missing sections) |
| Qwen_Qwen3-Coder-30B-A3B-Instruct | 3 | rejected: does not reach shelf tip (200 mm); missing wall or shelf-seat contact; missing bracket section at x = 3.5 mm (197 missing sections) |
| gemma2_2b | 1 | rejected: does not reach shelf tip (200 mm); missing wall or shelf-seat contact; missing bracket section at x = 100.5 mm (100 missing sections) |
| gemma3_270m | 1 | crashed: ValueError: not enough values to unpack (expected 3, got 2) |
| gemma3_4b | 1 | crashed: KeyError: 'PROFILE' |
| llama3.2_1b | 1 | crashed: SyntaxError: invalid syntax |
| llama3.2_3b | 1 | rejected: minimum feature is below 1.2 mm; missing wall or shelf-seat contact |
| openai_gpt-oss-120b | 1 | rejected: does not reach shelf tip (200 mm); missing bracket section at x = 20.5 mm (180 missing sections) |
| openai_gpt-oss-120b | 2 | rejected: does not reach shelf tip (200 mm); missing bracket section at x = 20.5 mm (180 missing sections) |
| openai_gpt-oss-20b | 1 | tested: 80% unseen survival, stated load pass |
| openai_gpt-oss-20b | 2 | tested: 0% unseen survival, stated load fail |
| openai_gpt-oss-20b | 3 | tested: 0% unseen survival, stated load fail |
| phi3.5_latest | 1 | rejected: missing wall or shelf-seat contact |
| phi4-mini_latest | 1 | crashed: SyntaxError: f-string: invalid syntax. Perhaps you forgot a comma? |
| qwen2.5-coder_0.5b | 1 | crashed: ModuleNotFoundError: No module named 'sympy' |
| qwen2.5-coder_3b | 1 | crashed: KeyError: 'PROFILE' |
| qwen2.5_0.5b | 1 | crashed: IndexError: tuple index out of range |
| qwen2.5_3b | 1 | rejected: minimum feature is below 1.2 mm; does not reach shelf tip (200 mm); missing wall or shelf-seat contact; missing bracket section at x = 25.5 mm (175 missing sections) |
| smollm2_135m | 1 | crashed: SyntaxError: '[' was never closed |
| smollm2_360m | 1 | crashed: KeyError: 'PROFILE' |
