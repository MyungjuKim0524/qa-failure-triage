# 주입 후속 실행 기록 (FU-007)

lab: `MyungjuKim0524/AcademyMessageManager-lab`, 기준 `main`=`7b9beaa`. 기준 run: `51085558918`(lab main, 전부 통과: postgres 141, unit 228(1 skip), playwright 5, vitest 123). 원본 데이터: `eval/injection_runs.followup.json`. 수집 경로는 `data/raw/` 기준(Git 제외). 오너 승인 2026-12-23: (1) P03 교체, (2) P04 카탈로그 갱신(재주입 없음), (3) F02·F03 평가용 증적 run.

## 1. P03 v2 (T-204의 P03 MISMATCH 대체)

| case_id | 브랜치 / 커밋 | PR | run id | ci_conclusion | 실패 step | 판정 |
|---|---|---|---|---|---|---|
| INJ-P03 (v2) | inj/INJ-P03-v2 / e9868fa | #30 | 51320933198 | failure | Backend PostgreSQL 17.6 integration tests | MATCH |

- 이전 설계(v1, `inj/INJ-P03` ad08cb6, run 51308686737): `require_classroom_access()`의 `staff_user_id` 조건 삭제. 호출처가 `app/main.py:131` 한 곳이고 그 경로를 검증하는 테스트가 타 직원 접근을 확인하지 않아 run success, JUnit이 기준과 동일(MISMATCH). 브랜치는 재현용으로 그대로 둔다.
- v2 설계(코드 읽기, **주입 전에** 예측 파일로 남김): `backend/app/modules/learningops/repository.py` `classrooms_for_principal()`에서 `ClassroomStaffAssignment.staff_user_id == user_id` 조건 한 줄(7b9beaa 126행) 삭제. 호출 경로는 `learningops/service.py:563`(GET /api/classrooms)과 `message_operations/repository.py:36 visible_classrooms` → `service.py:241 summary`, `:268 todo`. 같은 역할의 다른 직원이 배정된 반이 미배정 직원에게도 목록에 보인다.
- 예상: 통합 테스트 단계에서 정확히 2건. `tests/test_phase9_message_operations_integration.py::test_scope_rbac_idor_csrf_and_revocation`(373행 `hidden["classrooms"] == []`)과 `::test_dashboard_todo_lists_unfinished_notices_per_class_lesson_by_urgency`(456행 `login("assistant2")...["items"] == []`). 나머지는 기준과 동일.
- 실측: 같은 2건만 실패(postgres 141 중 2 failed). unit 228(1 skip), vitest 123, playwright 5는 기준과 동일, ruff 통과. 예상과 실측 차이 없음(예상 목록을 실측에 맞춰 고치지 않았다).
- 대표 메시지: `AssertionError: assert ([{'total': 2, ...}] == [] ... Left contains one more item`, `assert [{'classroom_id': 1, ...}] == [] ... Left contains 2 more items`.

## 2. F02·F03 평가용 증적 run (실패 → `--failed` 재실행 → 통과)

같은 브랜치·커밋으로 닫힌 PR을 다시 열어 새 `pull_request` run(attempt 1)을 받았다. `gh run rerun`으로 기존 run을 다시 돌리지 않았다. 코드 변경 없음.

| case_id | 커밋 | PR | 증적 run id | 시도 | 최종 run.conclusion | 남은 JUnit artifact |
|---|---|---|---|---|---|---|
| INJ-F02 | 9228048 | #28 | 51321541592 | 2 (실패 → 통과) | success | junit-backend-1, junit-backend-2, junit-e2e-1, junit-frontend-1 |
| INJ-F03 | f724e70 | #29 | 51321031506 | 4 (실패 3 → 통과) | success | junit-backend-1, junit-e2e-1, junit-frontend-1, junit-frontend-2, junit-frontend-3, junit-frontend-4 |

### INJ-F02 증적 run 51321541592 attempt별
| attempt | 결론 | 실패 step | 실패 testcase |
|---|---|---|---|
| 1 | failure | Backend: Backend unit tests (no DB) | tests/test_probe_race.py::test_probe_thread_race |
| 2 | success | - | - |

### INJ-F03 증적 run 51321031506 attempt별
| attempt | 결론 | 실패 step | 실패 testcase |
|---|---|---|---|
| 1 | failure | Frontend: Frontend unit tests (Vitest) | src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server |
| 2 | failure | 〃 | 〃 |
| 3 | failure | 〃 | 〃 |
| 4 | success | - | - |

### 증적을 얻기 전 받은 통과 run (기록만)
| case_id | run id | attempt 1 | 비고 |
|---|---|---|---|
| INJ-F02 | 51320982821 | success | PR #28을 처음 다시 열었을 때의 run. attempt 1이 통과해 증적으로 쓰지 않고, PR을 닫았다 다시 열어 새 run(51321541592)을 받았다. |

### 기존 비율 측정 run (T-205, 그대로 유지)
| case_id | run id | 시도 | 관측 실패/통과 | 최종 run.conclusion |
|---|---|---|---|---|
| INJ-F02 | 51313314319 | 6 | 2 / 4 | failure |
| INJ-F03 | 51313333273 | 10 | 5 / 5 | failure |

### 관측 비율 변화
- F02: 측정 run 2/6(0.33). 새 backend job 실행 3회(51320982821 attempt 1 통과, 51321541592 attempt 1 실패·attempt 2 통과)를 더하면 3/9(0.33).
- F03: 측정 run 5/10(0.50). 새 frontend job 실행 4회(실패 3, 통과 1)를 더하면 8/14(0.57).
- 주의: 증적 run은 첫 통과에서 멈추는 규칙이라 재실행 결과는 선택된 표본이다. 합산 비율은 참고용이며, 비율의 기록은 기존 측정 run이 맡는다. 편향 없는 첫 시도 표본은 F02 1 실패/2 run, F03 1 실패/1 run이다.

## 3. 관찰
- 증적 run의 최종 `run.conclusion`은 success다(마지막 attempt 기준). `run.conclusion`만으로 정의한 `ci_conclusion` 라벨은 이 run을 통과로 본다. 실패한 attempt는 attempt별 데이터에만 남는다(T-206 라벨 정의에서 결정 필요).
- `--failed` 재실행은 모든 attempt의 JUnit(`junit-<job>-<n>`)을 남기지만, 전체 재실행(기존 측정 run)은 마지막 attempt의 JUnit만 남긴다. `--failed`는 실패한 job만 다시 실행하므로 통과한 job의 artifact는 attempt 1 것만 있다(F03의 backend·e2e, F02의 frontend·e2e).
- 모든 lab PR(#28~#30)은 병합 없이 닫았고 브랜치는 보존했으며 lab main은 변경하지 않았다.
