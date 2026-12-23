# 주입 배치 3 실행 기록 (T-205, FLAKY)

lab: `MyungjuKim0524/AcademyMessageManager-lab`, 기준 `main`=`7b9beaa`. 항목마다 `inj/<case_id>` 브랜치 1커밋, PR(병합 없이 닫음), 같은 SHA 재실행. 원본: `eval/injection_runs.batch3.json`.

| case_id | 브랜치 / 커밋 | PR | run id | 시도 수 | 관측 통과/실패 | 판정 |
|---|---|---|---|---|---|---|
| INJ-F01 | inj/INJ-F01 / c6b62b4 | #27 | 51313298016 | 2 | 1 / 1 (50%) | MATCH |
| INJ-F02 | inj/INJ-F02 / 9228048 | #28 | 51313314319 | 6 | 4 / 2 (33%) | MATCH |
| INJ-F03 | inj/INJ-F03 / f724e70 | #29 | 51313333273 | 10 | 5 / 5 (50%) | MATCH |

## INJ-F01 attempt별
| attempt | 결론 | 실패 step | 실패 testcase |
|---|---|---|---|
| 1 | failure | Backend: Backend unit tests (no DB) | tests/test_probe_seed.py::test_probe_seed_by_run_attempt |
| 2 | success | - | - |
- 대표 메시지: `assert 0.13436424411240122 >= 0.5 (seeded value 0.134 below threshold on attempt 1)`
- attempt 1 failed (Random(1)=0.134<0.5), attempt 2 passed (Random(2)=0.956) via gh run rerun --failed. Observed 1 fail / 1 pass. junit-backend-1 and junit-backend-2 both collected. Design-based flakiness, not real nondeterminism (catalog limitation).

## INJ-F02 attempt별
| attempt | 결론 | 실패 step | 실패 testcase |
|---|---|---|---|
| 1 | failure | Backend: Backend unit tests (no DB) | tests/test_probe_race.py::test_probe_thread_race |
| 2 | success | - | - |
| 3 | success | - | - |
| 4 | success | - | - |
| 5 | success | - | - |
| 6 | failure | Backend: Backend unit tests (no DB) | tests/test_probe_race.py::test_probe_thread_race |
- 대표 메시지: `assert False  (tests/test_probe_race.py:17 assert flag['set'])`
- 6 attempts via full gh run rerun: observed 2 fail (attempts 1, 6) / 4 pass = 33% failure, inside the catalog's expected 30-60%. Only the probe test failed; other jobs unaffected.

## INJ-F03 attempt별
| attempt | 결론 | 실패 step | 실패 testcase |
|---|---|---|---|
| 1 | success | - | - |
| 2 | success | - | - |
| 3 | failure | Frontend: Frontend unit tests (Vitest) | src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server |
| 4 | failure | Frontend: Frontend unit tests (Vitest) | src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server |
| 5 | failure | Frontend: Frontend unit tests (Vitest) | src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server |
| 6 | success | - | - |
| 7 | success | - | - |
| 8 | failure | Frontend: Frontend unit tests (Vitest) | src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server |
| 9 | success | - | - |
| 10 | failure | Frontend: Frontend unit tests (Vitest) | src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server |
- 대표 메시지: `AssertionError: expected false to be true // Object.is equality`
- 10 attempts via full gh run rerun <run-id> (rerun --failed cannot be used after a success). Observed 5 fail (3,4,5,8,10) / 5 pass = 50%, equal to design. Attempt 1 passed, so the PR check was green; the failing attempts are part of the same run. Only serverWake.test.ts treats-any-answer-below-500 failed. PASS_WITH_NOTE checks: (1) rerun method confirmed, (2) ratio recorded, (3) failing attempts included in the collected run.

## 한계
GitHub keeps only the latest attempt's JUnit artifacts for fully rerun runs (F02: junit-*-6, F03: junit-*-10); per-attempt failing testcases for earlier attempts come from collected step logs (logs/attempt-N). F01 used rerun --failed so junit-backend-1 and -2 both exist.
- 재실행은 lab run에만, 정해진 횟수까지만 수행(F01 rerun --failed 1회, F02 5회, F03 9회). PR #27~#29 닫음, 브랜치 보존, lab main 변경 없음.
