# 주입 배치 2 실행 기록 (T-204)

lab: `MyungjuKim0524/AcademyMessageManager-lab`, 기준 `main`=`7b9beaa`. 각 항목은 `inj/<case_id>` 브랜치 1커밋, PR(병합 없이 닫음), CI run attempt 1. 기준 run: `51085558918`(lab main, 전부 통과: postgres 141, unit 228, playwright 5, vitest 123). 원본 데이터: `eval/injection_runs.batch2.json`. 수집 경로는 `data/raw/` 기준(Git 제외).

| case_id | 브랜치 / 커밋 | PR | run id | ci_conclusion | 실패 step | 판정 |
|---|---|---|---|---|---|---|
| INJ-P01 | inj/INJ-P01 / 5cc7689 | #11 | 51308571815 | failure | Backend PostgreSQL 17.6 integration tests | MATCH |
| INJ-P02 | inj/INJ-P02 / bc6b62f | #12 | 51308643686 | failure | Backend PostgreSQL 17.6 integration tests | MATCH |
| INJ-P03 | inj/INJ-P03 / ad08cb6 | #13 | 51308686737 | success | (없음) | MISMATCH |
| INJ-P04 | inj/INJ-P04 / 1d4f636 | #14 | 51308706037 | failure | Backend PostgreSQL 17.6 integration tests | PARTIAL |
| INJ-P05 | inj/INJ-P05 / 088900f | #15 | 51308720776 | failure | Backend unit tests (no DB) | MATCH |
| INJ-P06 | inj/INJ-P06 / fbbf47c | #16 | 51308738304 | failure | Backend unit tests (no DB) | MATCH |
| INJ-P07 | inj/INJ-P07 / 0992b7f | #17 | 51308755836 | failure | Backend unit tests (no DB) | MATCH |
| INJ-P08 | inj/INJ-P08 / 2b047cb | #18 | 51308777069 | failure | Frontend unit tests (Vitest) | MATCH |
| INJ-T01 | inj/INJ-T01 / 7925da0 | #19 | 51308798336 | failure | Backend PostgreSQL 17.6 integration tests | MATCH |
| INJ-T02 | inj/INJ-T02 / e5afe43 | #20 | 51308818500 | failure | Run Playwright E2E against FastAPI + Vite + isolated PostgreSQL 17.6 | MATCH |
| INJ-T03 | inj/INJ-T03 / 368b228 | #21 | 51308838870 | failure | Backend unit tests (no DB) | MATCH |
| INJ-T04 | inj/INJ-T04 / e2396fd | #22 | 51308859568 | failure | Frontend unit tests (Vitest) | MATCH |
| INJ-T05 | inj/INJ-T05 / aee3d3a | #23 | 51312211951 | failure | Backend unit tests (no DB) | MATCH |
| INJ-T06 | inj/INJ-T06 / 464190b | #24 | 51308892917 | failure | Backend unit tests (no DB) | MATCH |
| INJ-T07 | inj/INJ-T07 / 9bbfa59 | #25 | 51308911668 | failure | Backend unit tests (no DB) | MATCH |
| INJ-T08 | inj/INJ-T08 / c674334 | #26 | 51308928953 | failure | Backend unit tests (no DB) | MATCH |

## 항목별 증적 (대표 메시지 / 다른 testcase 동반 실패 비교)
- **INJ-P01** (MATCH): `assert 66.7 == 80.0` — postgres 141 tests, 2 failed: test_class_attendance_counts_match_hand_calculation (expected) + test_student_attendance_rows_cover_period_rules (same rate definition, catalog anticipated). unit/frontend/e2e identical to baseline 51085558918 (228/123/5, 0 failed)
- **INJ-P02** (MATCH): `assert 0.0 is None` — postgres 3 failed: test_empty_period_returns_zero_counts_and_no_rates (expected) + test_student_attendance_rows_cover_period_rules + test_student_attendance_history_and_period_filter (same None->0.0 cause, catalog anticipated). Others identical to baseline
- **INJ-P03** (MISMATCH): `(none; run success)` — All 4 junit files identical to baseline (postgres 141/0 failed). Removing the staff_user_id condition surfaced nowhere. Estimated cause: require_classroom_access has a single caller (app/main.py:131, class-name based legacy route) and no test checks cross-staff access through it; the named catalog tests exercise a different scope check. Not redesigned (owner item; report only)
- **INJ-P04** (PARTIAL): `assert 200 == 403` — postgres 15 failed (catalog named 3). Named: test_roles_csrf_and_classroom_scope_are_enforced and test_admin_flow_scope_privacy_csrf_and_concurrent_duplicate failed; test_scope_rbac_idor_csrf_and_revocation did NOT fail. 13 extra failures across phase 6a/6b/7/8/81/9/114b modules, all the same signature (expected 403 CSRF_FAILED, got 2xx/400). Single root cause, classification evident; set is broader than the catalog. unit/frontend/e2e identical to baseline. ruff passed (no F401)
- **INJ-P05** (MATCH): `assert date(2026,12,23) == date(2026,12,17)` — unit 4 failed: the 3 catalog tests + test_a_naive_datetime_is_refused (injection replaced the whole body so the ValueError is also gone; same root cause; overlaps P06's test). ruff passed
- **INJ-P06** (MATCH): `Failed: DID NOT RAISE <class 'ValueError'>` — unit exactly 1 failed: test_a_naive_datetime_is_refused. Others identical to baseline
- **INJ-P07** (MATCH): `AssertionError: assert 'academy_db_pool_capacity 10.0' in '# HELP academy_http_requests_total Completed HTTP requests...` — unit exactly 1 failed: test_pool_gauges_follow_the_pool_at_scrape_time. PASS_WITH_NOTE check: pytest message starts with the expected `assert 'academy_db_pool_capacity 10.0' in '<text>'`; the junit message carries the full scraped text after `in`, so the signature up to `in` matches and the whole line does not fit the substring form (as the catalog suspected)
- **INJ-P08** (MATCH): `expected 1 to be undefined` — vitest exactly 1 failed of 123: workingContext.test.ts > adds the return path to a link and parses ids strictly. backend/e2e identical to baseline
- **INJ-T01** (MATCH): `assert 80.0 == 85.0` — postgres exactly 1 failed: test_class_attendance_counts_match_hand_calculation. Others identical to baseline
- **INJ-T02** (MATCH): `Test timeout of 30000ms exceeded.` — playwright exactly 1 of 5 failed: workflows.spec.ts excel-preview-and-confirm test (expected). backend/frontend identical to baseline
- **INJ-T03** (MATCH): `assert date(2026,12,23) == date(2026,12,17)` — unit exactly 1 failed: test_the_default_is_now_in_korea. Injection keeps `_ = (before, after)` to avoid ruff F841 (ruff passed)
- **INJ-T04** (MATCH): `rawData.some is not a function / Unable to find an element with the text ...` — vitest 3 AnalyticsPage testcases failed + 3 'unhandled errors' pseudo-testcases (TypeError rawData.some is not a function) so junit tests=126. Failures confined to AnalyticsPage.test.tsx. backend/e2e identical to baseline. Catalog's uncertainty resolved: runtime TypeError plus text-not-found
- **INJ-T05** (MATCH): `assert "'어휘' 점수 'x'를 숫자로 읽을수 없습니다" in [...]` — unit exactly 1 failed: test_blocks_students_scores_and_validation. Evidence run is the reopened PR run 51312211951. First run 51308873466 (same commit aee3d3a, attempt 1) hit an infrastructure hang: E2E job step 'Install frontend dependencies and Playwright Chromium' ran 26:30->41:12 UTC (~15 min) until cancelled by the platform, run conclusion failure (Backend failure was the same). Per coordinator, PR 23 was closed and reopened once to get a fresh attempt-1 run; the cancelled run is not used as evidence
- **INJ-T06** (MATCH): `Right contains one more item: ('correctCount', 'totalCount보다 클 수 없습니다.')` — unit exactly 1 failed: test_validation_order_matches_java. Others identical to baseline
- **INJ-T07** (MATCH): `At index 1 diff: '출결' != '학생명'` — unit exactly 1 failed: test_parse_accepts_whitelisted_variables_only. Others identical to baseline
- **INJ-T08** (MATCH): `assert 404 == 401` — unit exactly 1 failed: test_database_apis_are_disabled_by_default. Others identical to baseline

## 요약
- MATCH 14, PARTIAL 1(P04), MISMATCH 1(P03). 독립 설계 항목(P06~P08, T06~T08)은 모두 MATCH, 수정 없음.
- **P03 MISMATCH**: run 전체 success, 기준 run과 JUnit 동일. 추정 원인: `require_classroom_access`의 호출처가 `app/main.py:131` 하나뿐이고 교차 직원 접근을 그 경로로 검증하는 테스트가 없다. 재설계하지 않음(보고만).
- **P04 PARTIAL**: 실패 15건(카탈로그 3건). 같은 서명(403 기대, 2xx/400 수신)이며 `test_scope_rbac_idor_csrf_and_revocation`은 실패하지 않았다. 분류는 증적에 드러남.
- **P07 확인**: 메시지가 `assert 'academy_db_pool_capacity 10.0' in '<전체 텍스트>'` 형태로 나와 기준(`in`까지)과 일치.
- **T05 인프라 hang**: 최초 run `51308873466`(같은 커밋 `aee3d3a`)의 E2E job이 'Install frontend dependencies and Playwright Chromium' step에서 약 15분(10:26→10:41 UTC) 멈춰 플랫폼이 취소했다. 코디네이터 지시로 PR #23을 닫았다 다시 열어 attempt 1 새 run `51312211951`을 만들었고 이를 증적으로 쓴다. 재실행(`gh run rerun`)은 쓰지 않았다.
- PR #11~#26 모두 닫음(병합 없음), 브랜치 보존, lab main 변경 없음.
