# GT-REAL 작업지 (T-206, 사실만)

연결: TASKS T-206, DEC-040(2), EVALUATION_PLAN §2·§5·§6, `evidence-archive/README.md`

## 읽는 법
- 이 파일은 **사실과 링크만** 적었다. 분류 제안, 원인 추정, 분석기(LLM) 출력, Evidence Pack, 프롬프트는 넣지 않았다. 아카이브 README의 "초기 가설" 칸도 옮기지 않았다.
- "규칙 판정"은 LLM 없는 규칙 경로(judge)가 낸 run 판정이다. **정답 라벨이 아니다.** 분류(category)는 규칙 경로 결과에서 가져오지 않았다.
- 원본 증적은 `evidence-archive/runs/<run id>/`(읽기 전용, `MANIFEST.sha256`로 검증, Git 제외). 이 저장소 worktree에는 없고 `D:\QA_agent\evidence-archive\`에 있다.
- 브랜치·PR·커밋 이름과 제목은 SUT 저장소 이력의 문구를 **그대로 옮긴 것**이다. 이 작업지의 판단이 아니다.
- 후속 변경 조회는 GitHub 읽기 전용 조회(`gh api` GET)로 했다. SUT 저장소 `MyungjuKim0524/AcademyMessageManager`.
- case_id는 `REAL-01`~`REAL-06`(오너 지정 순서)이다.

## 라벨 규칙 (오너가 채울 때)
- **허용 분류(`category`)**: `PRODUCT_DEFECT`, `TEST_DEFECT`, `ENVIRONMENT`, `FLAKY`, `NOT_RUN`. `TO_INVESTIGATE`는 정답 라벨로 쓸 수 없다(`parse_labels`가 거부).
- **분류 정의 위치**: `docs/planning/PRD.md` 18행(용어: 실패 분류), `docs/planning/EVALUATION_PLAN.md` §2 표(분류별 주입 예시), 형식은 같은 문서 §2 "라벨 형식".
- **근거 링크는 필수**(`evidence_links`가 비면 `parse_labels` 거부). 오너가 후속 PR·커밋·문서를 근거로 단다(EVALUATION_PLAN §2).
- 행 형식(`gt-v1.jsonl`): `case_id, source=REAL, authored_by=NA, run_ref, test_key, category, root_cause_files[], expected_verdict(PASS|FAIL|BLOCKED|UNSTABLE), evidence_links[], labeled_by, labeled_at`. `root_cause_files`는 SUT 저장소 기준 상대 경로.
- 아래 각 케이스의 `run_ref`(제안 형식 `archive/<run id>@attempt<n>`)와 `test_key`(규칙 경로가 읽은 값)는 사실이라 미리 적었다. 나머지는 오너가 채운다.

## 요약
| case_id | run | ROLE | 이벤트 | 브랜치 | head | 규칙 판정 | 실패 테스트 |
|---|---|---|---|---|---|---|---|
| REAL-01 | 50028571454 | FAIL | push | main | `6bd1e28d9` | FAIL | `MessageOperationsPage > opens the class being worked on in another scr` |
| REAL-02 | 50027729111 | RERUN | pull_request | docs/month-start-boundary | `9db77696c` | UNSTABLE | `MessageOperationsPage > opens the class being worked on in another scr` |
| REAL-03 | 50083115790 | FAIL | push | main | `c71dd3c23` | FAIL | `test_status_changes_outside_the_api_leave_dated_pauses` |
| REAL-04 | 50087821169 | FAIL | pull_request | docs/branch-auto-delete | `dfbd222d4` | FAIL | `test_status_changes_outside_the_api_leave_dated_pauses` |
| REAL-05 | 50130672035 | FAIL | pull_request | fix/business-day-clock | `ea6de8d4d` | FAIL | `Task 14-A2: 핵심 교육 업무 E2E (R20, R14) › 분석 화면에서 출결·성적 원본 기록으로 이동할 수 있다` |
| REAL-06 | 50690726798 | FAIL | push | main | `6369321c2` | FAIL | `AnalyticsPage > lists students who need attention with every reason, a` |

## REAL-01 — run 50028571454

### 사실
- run: https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50028571454 · ROLE `FAIL` · 이벤트 `push` · 브랜치 `main` · attempt 1 (최종 conclusion `failure`) · 시작 2026-12-17T10:11:19Z
- head: [`6bd1e28d983fc00cc230e85c1b05edf017beb24c`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/6bd1e28d983fc00cc230e85c1b05edf017beb24c) · 제목: Merge pull request #21 from MyungjuKim0524/docs/month-start-boundary
- head의 부모: `e06c2976c`(BASE_BEFORE run 50027604484, success), `9db77696c`(REAL-02의 head)
- head가 속한 PR: [#21](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/21) docs: close the month-start E2E boundary item as not applicable (merged)
- job·단계 결과(run.json): Frontend = failure (실패 단계: Frontend unit tests (Vitest)); E2E = success; Backend = success
- JUnit 건수(tests/failed/skipped): backend pytest-postgres 141/0/0, pytest-unit 194/0/1 · e2e playwright 5/0/0 · frontend vitest 121/**1**/0
- 규칙 판정(judge): **FAIL** · 규칙 경로 클러스터 1개
  - 실패 테스트 `test_key` = `src/features/message-operations/MessageOperationsPage.test.tsx::MessageOperationsPage > opens the class being worked on in another screen` (도구 vitest, 검사 vitest, 발생 1회)
- JUnit 실패 메시지(첫 줄): `expected "vi.fn()" to be called with arguments: [ 2, Any<String>, Any<String>, …(3) ]  Number of calls: 0`
- 원본 증적: `evidence-archive/runs/50028571454/` (`ROLE.txt`, `run.json`, `log-attempt1.txt`, `log-failed.txt`, `artifacts/junit-*/*.xml`)
- 실패 테스트 파일: `frontend/src/features/message-operations/MessageOperationsPage.test.tsx` (head에서 존재 확인: 예) · [head 시점 파일](https://github.com/MyungjuKim0524/AcademyMessageManager/blob/6bd1e28d983fc00cc230e85c1b05edf017beb24c/frontend/src/features/message-operations/MessageOperationsPage.test.tsx)

### 이후 변경 (GitHub 읽기 전용 조회)
- 이 run 시작 이후 `frontend/src/features/message-operations/MessageOperationsPage.test.tsx`를 바꾼 커밋: **1건**
  - [`2d528c42b`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/2d528c42b1f0c89b116bd575c86869cc96419f6b) 2026-12-17T10:28:53Z test(message-operations): wait for the list request instead of asserting right away — [#22](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22)
- archive에 있는 후속 run(아카이브 README "관련 후속 실행" 칸의 run 중 보관된 것) 과 head→후속 head 비교:
  - run 50031777402 · `pull_request` · `test/fix-message-ops-flaky-wait` · [`2d528c42b`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/2d528c42b1f0c89b116bd575c86869cc96419f6b) · test(message-operations): wait for the list request instead of asserting right away · 결과 success · PR: [#22](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22) test(message-operations): wait for the list request instead of asserting right away
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/6bd1e28d983fc00cc230e85c1b05edf017beb24c...2d528c42b1f0c89b116bd575c86869cc96419f6b): status `ahead`, ahead 1 / behind 0, 커밋 1건, 변경 파일 1개
    - 커밋: `2d528c42b` test(message-operations): wait for the list request instead of asserting right away
    - 변경 파일: `frontend/src/features/message-operations/MessageOperationsPage.test.tsx`(modified +2/-1)
  - run 50032187455 · `push` · `main` · [`17b263da0`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/17b263da0ee21d1c92d54e80bab7f6de97d8176e) · Merge pull request #22 from MyungjuKim0524/test/fix-message-ops-flaky… · 결과 success · PR: [#22](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22) test(message-operations): wait for the list request instead of asserting right away
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/6bd1e28d983fc00cc230e85c1b05edf017beb24c...17b263da0ee21d1c92d54e80bab7f6de97d8176e): status `ahead`, ahead 2 / behind 0, 커밋 2건, 변경 파일 1개
    - 커밋: `2d528c42b` test(message-operations): wait for the list request instead of asserting right away; `17b263da0` Merge pull request #22 from MyungjuKim0524/test/fix-message-ops-flaky-wait
    - 변경 파일: `frontend/src/features/message-operations/MessageOperationsPage.test.tsx`(modified +2/-1)

### 오너가 채울 칸
| 칸 | 값 |
|---|---|
| run_ref | `archive/50028571454@attempt1` (제안) |
| test_key | `src/features/message-operations/MessageOperationsPage.test.tsx::MessageOperationsPage > opens the class being worked on in another screen` (규칙 경로가 읽은 값) |
| category | |
| root_cause_files | |
| expected_verdict | |
| evidence_links | |
| 메모 | |

## REAL-02 — run 50027729111

### 사실
- run: https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50027729111 · ROLE `RERUN` · 이벤트 `pull_request` · 브랜치 `docs/month-start-boundary` · attempt 2 (최종 conclusion `success`) · 시작 2026-12-17T10:06:44Z
- head: [`9db77696cb185f4cd27d638b5006e82d6214ec97`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/9db77696cb185f4cd27d638b5006e82d6214ec97) · 제목: docs: close the month-start E2E boundary item as not applicable
- head의 부모: `e06c2976c`(BASE_BEFORE run 50027604484, success)
- head가 속한 PR: [#21](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/21) docs: close the month-start E2E boundary item as not applicable (merged)
- job·단계 결과(run.json): Frontend = success; Backend = success; E2E = success
- JUnit 건수(tests/failed/skipped): attempt 1: backend 141/0/0 + 194/0/1, e2e 5/0/0, frontend vitest 121/**1**/0 · attempt 2: frontend vitest 121/0/0 (artifact `junit-frontend-2`)
- 규칙 판정(judge): **UNSTABLE** · 규칙 경로 클러스터 1개
  - 실패 테스트 `test_key` = `src/features/message-operations/MessageOperationsPage.test.tsx::MessageOperationsPage > opens the class being worked on in another screen` (도구 vitest, 검사 vitest, 발생 1회)
- JUnit 실패 메시지(첫 줄): `(attempt 1) expected "vi.fn()" to be called with arguments: [ 2, Any<String>, Any<String>, …(3) ]  Number of calls: 0 / (attempt 2) 실패 없음`
- 원본 증적: `evidence-archive/runs/50027729111/` (`ROLE.txt`, `run.json`, `log-attempt1.txt`, `log-attempt2.txt`, `log-failed.txt`, `artifacts/junit-*/*.xml`)
- 실패 테스트 파일: `frontend/src/features/message-operations/MessageOperationsPage.test.tsx` (head에서 존재 확인: 예) · [head 시점 파일](https://github.com/MyungjuKim0524/AcademyMessageManager/blob/9db77696cb185f4cd27d638b5006e82d6214ec97/frontend/src/features/message-operations/MessageOperationsPage.test.tsx)

### 이후 변경 (GitHub 읽기 전용 조회)
- 이 run 시작 이후 `frontend/src/features/message-operations/MessageOperationsPage.test.tsx`를 바꾼 커밋: **1건**
  - [`2d528c42b`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/2d528c42b1f0c89b116bd575c86869cc96419f6b) 2026-12-17T10:28:53Z test(message-operations): wait for the list request instead of asserting right away — [#22](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22)
- archive에 있는 후속 run(아카이브 README "관련 후속 실행" 칸의 run 중 보관된 것) 과 head→후속 head 비교:
  - run 50031777402 · `pull_request` · `test/fix-message-ops-flaky-wait` · [`2d528c42b`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/2d528c42b1f0c89b116bd575c86869cc96419f6b) · test(message-operations): wait for the list request instead of asserting right away · 결과 success · PR: [#22](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22) test(message-operations): wait for the list request instead of asserting right away
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/9db77696cb185f4cd27d638b5006e82d6214ec97...2d528c42b1f0c89b116bd575c86869cc96419f6b): status `ahead`, ahead 2 / behind 0, 커밋 2건, 변경 파일 1개
    - 커밋: `6bd1e28d9` Merge pull request #21 from MyungjuKim0524/docs/month-start-boundary; `2d528c42b` test(message-operations): wait for the list request instead of asserting right away
    - 변경 파일: `frontend/src/features/message-operations/MessageOperationsPage.test.tsx`(modified +2/-1)
  - run 50032187455 · `push` · `main` · [`17b263da0`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/17b263da0ee21d1c92d54e80bab7f6de97d8176e) · Merge pull request #22 from MyungjuKim0524/test/fix-message-ops-flaky… · 결과 success · PR: [#22](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22) test(message-operations): wait for the list request instead of asserting right away
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/9db77696cb185f4cd27d638b5006e82d6214ec97...17b263da0ee21d1c92d54e80bab7f6de97d8176e): status `ahead`, ahead 3 / behind 0, 커밋 3건, 변경 파일 1개
    - 커밋: `6bd1e28d9` Merge pull request #21 from MyungjuKim0524/docs/month-start-boundary; `2d528c42b` test(message-operations): wait for the list request instead of asserting right away; `17b263da0` Merge pull request #22 from MyungjuKim0524/test/fix-message-ops-flaky-wait
    - 변경 파일: `frontend/src/features/message-operations/MessageOperationsPage.test.tsx`(modified +2/-1)

### 오너가 채울 칸
| 칸 | 값 |
|---|---|
| run_ref | `archive/50027729111@attempts1-2` (제안) |
| test_key | `src/features/message-operations/MessageOperationsPage.test.tsx::MessageOperationsPage > opens the class being worked on in another screen` (규칙 경로가 읽은 값) |
| category | |
| root_cause_files | |
| expected_verdict | |
| evidence_links | |
| 메모 | |

## REAL-03 — run 50083115790

### 사실
- run: https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50083115790 · ROLE `FAIL` · 이벤트 `push` · 브랜치 `main` · attempt 1 (최종 conclusion `failure`) · 시작 2026-12-17T15:02:39Z
- head: [`c71dd3c23bd3cfa2b690336fc3a2163763f863ee`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/c71dd3c23bd3cfa2b690336fc3a2163763f863ee) · 제목: Merge pull request #26 from MyungjuKim0524/docs/post-pr25-sync
- head의 부모: `9b8b67960`(BASE_BEFORE run 50078300101, success), `994d6b4c7`
- head가 속한 PR: [#26](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/26) docs: sync with PR #25 and record ADR 0002 (modular monolith) (merged)
- job·단계 결과(run.json): E2E = success; Frontend = success; Backend = failure (실패 단계: Backend PostgreSQL 17.6 integration tests)
- JUnit 건수(tests/failed/skipped): backend pytest-postgres 141/**1**/0, pytest-unit 194/0/1 · e2e 5/0/0 · frontend 123/0/0
- 규칙 판정(judge): **FAIL** · 규칙 경로 클러스터 1개
  - 실패 테스트 `test_key` = `tests.test_phase71_stabilization_integration::test_status_changes_outside_the_api_leave_dated_pauses` (도구 pytest, 검사 pytest-postgres, 발생 1회)
- JUnit 실패 메시지(첫 줄): `AssertionError: assert [(datetime.da...ATUS_CHANGE')] == [(datetime.da...ATUS_CHANGE')]`
- 원본 증적: `evidence-archive/runs/50083115790/` (`ROLE.txt`, `run.json`, `log-attempt1.txt`, `log-failed.txt`, `artifacts/junit-*/*.xml`)
- 실패 테스트 파일: `backend/tests/test_phase71_stabilization_integration.py` (head에서 존재 확인: 예) · [head 시점 파일](https://github.com/MyungjuKim0524/AcademyMessageManager/blob/c71dd3c23bd3cfa2b690336fc3a2163763f863ee/backend/tests/test_phase71_stabilization_integration.py)

### 이후 변경 (GitHub 읽기 전용 조회)
- 이 run 시작 이후 `backend/tests/test_phase71_stabilization_integration.py`를 바꾼 커밋: **3건**
  - [`8ad244fd4`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/8ad244fd45aa834c51f7f1eeef8f75094447ad5b) 2026-12-17T18:45:05Z test: expect the pause trigger's business day, not the runner's date — [#28](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/28)
  - [`ea6de8d4d`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/ea6de8d4d8edc3a8ef2a2cb017e07bd801585f5d) 2026-12-17T18:49:18Z fix: use one business day (Korea) instead of the server's local date — [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29)
  - [`fbe15f4f1`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/fbe15f4f1f3493d303aba14a05926d00484b627d) 2026-12-17T19:03:00Z Merge remote-tracking branch 'origin/main' into fix/business-day-clock — [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29)
- archive에 있는 후속 run(아카이브 README "관련 후속 실행" 칸의 run 중 보관된 것 + 같은 파일을 바꾼 PR의 run `50129803991`) 과 head→후속 head 비교:
  - 아카이브 README는 후속 실행으로 `50133554189`도 적었으나 아카이브에 보관되어 있지 않다(조회하지 않음).
  - run 50129803991 · `pull_request` · `test/pause-trigger-business-date` · [`8ad244fd4`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/8ad244fd45aa834c51f7f1eeef8f75094447ad5b) · test: expect the pause trigger's business day, not the runner's date · 결과 success · PR: [#28](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/28) test: expect the pause trigger's business day, not the runner's date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/c71dd3c23bd3cfa2b690336fc3a2163763f863ee...8ad244fd45aa834c51f7f1eeef8f75094447ad5b): status `ahead`, ahead 1 / behind 0, 커밋 1건, 변경 파일 1개
    - 커밋: `8ad244fd4` test: expect the pause trigger's business day, not the runner's date
    - 변경 파일: `backend/tests/test_phase71_stabilization_integration.py`(modified +14/-5)
  - run 50131398334 · `pull_request` · `fix/business-day-clock` · [`bab1a4c5e`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/bab1a4c5e26f667046e38168d7751b11511f0aed) · fix: use one business day (Korea) instead of the server's local date · 결과 success · PR: [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29) fix: use one business day (Korea) instead of the server's local date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/c71dd3c23bd3cfa2b690336fc3a2163763f863ee...bab1a4c5e26f667046e38168d7751b11511f0aed): status `ahead`, ahead 2 / behind 0, 커밋 2건, 변경 파일 19개
    - 커밋: `ea6de8d4d` fix: use one business day (Korea) instead of the server's local date; `bab1a4c5e` test(e2e): run the browser in Korean time
    - 변경 파일: `AGENTS.md`(modified +1/-0), `backend/app/clock.py`(added +22/-0), `backend/app/modules/academics/service.py`(modified +9/-8), `backend/app/modules/analytics/service.py`(modified +8/-7), `backend/app/modules/auth/dependencies.py`(modified +3/-2), `backend/app/modules/learningops/repository.py`(modified +3/-3), `backend/app/modules/lesson_upload/service.py`(modified +2/-1), `backend/app/modules/message_operations/service.py`(modified +3/-2), `backend/scripts/seed_e2e.py`(modified +3/-2), `backend/tests/test_auth_rbac_integration.py`(modified +4/-3), `backend/tests/test_clock.py`(added +53/-0), `backend/tests/test_phase10_analytics_integration.py`(modified +5/-4), `backend/tests/test_phase115a_seed_demo.py`(modified +2/-2), `backend/tests/test_phase6a_learningops_integration.py`(modified +6/-6), `backend/tests/test_phase6b_staff_management_integration.py`(modified +2/-2), `backend/tests/test_phase71_stabilization_integration.py`(modified +3/-1), `backend/tests/test_phase7_academics_integration.py`(modified +2/-1), `backend/tests/test_phase81_class_progress_integration.py`(modified +4/-3), `frontend/playwright.config.ts`(modified +4/-0)
  - run 50134157536 · `push` · `main` · [`493c0ff5f`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/493c0ff5f126e126bb66fde5c7e03f9da8313e01) · Merge pull request #29 from MyungjuKim0524/fix/business-day-clock · 결과 success · PR: [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29) fix: use one business day (Korea) instead of the server's local date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/c71dd3c23bd3cfa2b690336fc3a2163763f863ee...493c0ff5f126e126bb66fde5c7e03f9da8313e01): status `ahead`, ahead 6 / behind 0, 커밋 6건, 변경 파일 19개
    - 커밋: `8ad244fd4` test: expect the pause trigger's business day, not the runner's date; `ea6de8d4d` fix: use one business day (Korea) instead of the server's local date; `71ec19b8b` Merge pull request #28 from MyungjuKim0524/test/pause-trigger-business-date; `bab1a4c5e` test(e2e): run the browser in Korean time; `fbe15f4f1` Merge remote-tracking branch 'origin/main' into fix/business-day-clock; `493c0ff5f` Merge pull request #29 from MyungjuKim0524/fix/business-day-clock
    - 변경 파일: `AGENTS.md`(modified +1/-0), `backend/app/clock.py`(added +22/-0), `backend/app/modules/academics/service.py`(modified +9/-8), `backend/app/modules/analytics/service.py`(modified +8/-7), `backend/app/modules/auth/dependencies.py`(modified +3/-2), `backend/app/modules/learningops/repository.py`(modified +3/-3), `backend/app/modules/lesson_upload/service.py`(modified +2/-1), `backend/app/modules/message_operations/service.py`(modified +3/-2), `backend/scripts/seed_e2e.py`(modified +3/-2), `backend/tests/test_auth_rbac_integration.py`(modified +4/-3), `backend/tests/test_clock.py`(added +53/-0), `backend/tests/test_phase10_analytics_integration.py`(modified +5/-4), `backend/tests/test_phase115a_seed_demo.py`(modified +2/-2), `backend/tests/test_phase6a_learningops_integration.py`(modified +6/-6), `backend/tests/test_phase6b_staff_management_integration.py`(modified +2/-2), `backend/tests/test_phase71_stabilization_integration.py`(modified +17/-6), `backend/tests/test_phase7_academics_integration.py`(modified +2/-1), `backend/tests/test_phase81_class_progress_integration.py`(modified +4/-3), `frontend/playwright.config.ts`(modified +4/-0)

### 오너가 채울 칸
| 칸 | 값 |
|---|---|
| run_ref | `archive/50083115790@attempt1` (제안) |
| test_key | `tests.test_phase71_stabilization_integration::test_status_changes_outside_the_api_leave_dated_pauses` (규칙 경로가 읽은 값) |
| category | |
| root_cause_files | |
| expected_verdict | |
| evidence_links | |
| 메모 | |

## REAL-04 — run 50087821169

### 사실
- run: https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50087821169 · ROLE `FAIL` · 이벤트 `pull_request` · 브랜치 `docs/branch-auto-delete` · attempt 1 (최종 conclusion `failure`) · 시작 2026-12-17T15:24:18Z
- head: [`dfbd222d4cec48902a25acdd706fe2ad254fe27b`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/dfbd222d4cec48902a25acdd706fe2ad254fe27b) · 제목: docs: record branch auto-delete and the fixed date basis, sync with main 493c0ff
- head의 부모: `c71dd3c23`(REAL-03의 head)
- head가 속한 PR: [#27](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/27) docs: record branch auto-delete and the fixed date basis, sync with main 493c0ff (merged)
- job·단계 결과(run.json): Backend = failure (실패 단계: Backend PostgreSQL 17.6 integration tests); E2E = success; Frontend = success
- JUnit 건수(tests/failed/skipped): backend pytest-postgres 141/**1**/0, pytest-unit 194/0/1 · e2e 5/0/0 · frontend 123/0/0
- 규칙 판정(judge): **FAIL** · 규칙 경로 클러스터 1개
  - 실패 테스트 `test_key` = `tests.test_phase71_stabilization_integration::test_status_changes_outside_the_api_leave_dated_pauses` (도구 pytest, 검사 pytest-postgres, 발생 1회)
- JUnit 실패 메시지(첫 줄): `AssertionError: assert [(datetime.da...ATUS_CHANGE')] == [(datetime.da...ATUS_CHANGE')]`
- 원본 증적: `evidence-archive/runs/50087821169/` (`ROLE.txt`, `run.json`, `log-attempt1.txt`, `log-failed.txt`, `artifacts/junit-*/*.xml`)
- 실패 테스트 파일: `backend/tests/test_phase71_stabilization_integration.py` (head에서 존재 확인: 예) · [head 시점 파일](https://github.com/MyungjuKim0524/AcademyMessageManager/blob/dfbd222d4cec48902a25acdd706fe2ad254fe27b/backend/tests/test_phase71_stabilization_integration.py)

### 이후 변경 (GitHub 읽기 전용 조회)
- 이 run 시작 이후 `backend/tests/test_phase71_stabilization_integration.py`를 바꾼 커밋: **3건**
  - [`8ad244fd4`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/8ad244fd45aa834c51f7f1eeef8f75094447ad5b) 2026-12-17T18:45:05Z test: expect the pause trigger's business day, not the runner's date — [#28](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/28)
  - [`ea6de8d4d`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/ea6de8d4d8edc3a8ef2a2cb017e07bd801585f5d) 2026-12-17T18:49:18Z fix: use one business day (Korea) instead of the server's local date — [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29)
  - [`fbe15f4f1`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/fbe15f4f1f3493d303aba14a05926d00484b627d) 2026-12-17T19:03:00Z Merge remote-tracking branch 'origin/main' into fix/business-day-clock — [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29)
- archive에 있는 후속 run(아카이브 README "관련 후속 실행" 칸의 run 중 보관된 것 + 같은 파일을 바꾼 PR의 run `50129803991`) 과 head→후속 head 비교:
  - run 50129803991 · `pull_request` · `test/pause-trigger-business-date` · [`8ad244fd4`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/8ad244fd45aa834c51f7f1eeef8f75094447ad5b) · test: expect the pause trigger's business day, not the runner's date · 결과 success · PR: [#28](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/28) test: expect the pause trigger's business day, not the runner's date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/dfbd222d4cec48902a25acdd706fe2ad254fe27b...8ad244fd45aa834c51f7f1eeef8f75094447ad5b): status `diverged`, ahead 1 / behind 1, 커밋 1건, 변경 파일 1개
    - 커밋: `8ad244fd4` test: expect the pause trigger's business day, not the runner's date
    - 변경 파일: `backend/tests/test_phase71_stabilization_integration.py`(modified +14/-5)
  - run 50131398334 · `pull_request` · `fix/business-day-clock` · [`bab1a4c5e`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/bab1a4c5e26f667046e38168d7751b11511f0aed) · fix: use one business day (Korea) instead of the server's local date · 결과 success · PR: [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29) fix: use one business day (Korea) instead of the server's local date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/dfbd222d4cec48902a25acdd706fe2ad254fe27b...bab1a4c5e26f667046e38168d7751b11511f0aed): status `diverged`, ahead 2 / behind 1, 커밋 2건, 변경 파일 19개
    - 커밋: `ea6de8d4d` fix: use one business day (Korea) instead of the server's local date; `bab1a4c5e` test(e2e): run the browser in Korean time
    - 변경 파일: `AGENTS.md`(modified +1/-0), `backend/app/clock.py`(added +22/-0), `backend/app/modules/academics/service.py`(modified +9/-8), `backend/app/modules/analytics/service.py`(modified +8/-7), `backend/app/modules/auth/dependencies.py`(modified +3/-2), `backend/app/modules/learningops/repository.py`(modified +3/-3), `backend/app/modules/lesson_upload/service.py`(modified +2/-1), `backend/app/modules/message_operations/service.py`(modified +3/-2), `backend/scripts/seed_e2e.py`(modified +3/-2), `backend/tests/test_auth_rbac_integration.py`(modified +4/-3), `backend/tests/test_clock.py`(added +53/-0), `backend/tests/test_phase10_analytics_integration.py`(modified +5/-4), `backend/tests/test_phase115a_seed_demo.py`(modified +2/-2), `backend/tests/test_phase6a_learningops_integration.py`(modified +6/-6), `backend/tests/test_phase6b_staff_management_integration.py`(modified +2/-2), `backend/tests/test_phase71_stabilization_integration.py`(modified +3/-1), `backend/tests/test_phase7_academics_integration.py`(modified +2/-1), `backend/tests/test_phase81_class_progress_integration.py`(modified +4/-3), `frontend/playwright.config.ts`(modified +4/-0)
  - run 50134157536 · `push` · `main` · [`493c0ff5f`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/493c0ff5f126e126bb66fde5c7e03f9da8313e01) · Merge pull request #29 from MyungjuKim0524/fix/business-day-clock · 결과 success · PR: [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29) fix: use one business day (Korea) instead of the server's local date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/dfbd222d4cec48902a25acdd706fe2ad254fe27b...493c0ff5f126e126bb66fde5c7e03f9da8313e01): status `diverged`, ahead 6 / behind 1, 커밋 6건, 변경 파일 19개
    - 커밋: `8ad244fd4` test: expect the pause trigger's business day, not the runner's date; `ea6de8d4d` fix: use one business day (Korea) instead of the server's local date; `71ec19b8b` Merge pull request #28 from MyungjuKim0524/test/pause-trigger-business-date; `bab1a4c5e` test(e2e): run the browser in Korean time; `fbe15f4f1` Merge remote-tracking branch 'origin/main' into fix/business-day-clock; `493c0ff5f` Merge pull request #29 from MyungjuKim0524/fix/business-day-clock
    - 변경 파일: `AGENTS.md`(modified +1/-0), `backend/app/clock.py`(added +22/-0), `backend/app/modules/academics/service.py`(modified +9/-8), `backend/app/modules/analytics/service.py`(modified +8/-7), `backend/app/modules/auth/dependencies.py`(modified +3/-2), `backend/app/modules/learningops/repository.py`(modified +3/-3), `backend/app/modules/lesson_upload/service.py`(modified +2/-1), `backend/app/modules/message_operations/service.py`(modified +3/-2), `backend/scripts/seed_e2e.py`(modified +3/-2), `backend/tests/test_auth_rbac_integration.py`(modified +4/-3), `backend/tests/test_clock.py`(added +53/-0), `backend/tests/test_phase10_analytics_integration.py`(modified +5/-4), `backend/tests/test_phase115a_seed_demo.py`(modified +2/-2), `backend/tests/test_phase6a_learningops_integration.py`(modified +6/-6), `backend/tests/test_phase6b_staff_management_integration.py`(modified +2/-2), `backend/tests/test_phase71_stabilization_integration.py`(modified +17/-6), `backend/tests/test_phase7_academics_integration.py`(modified +2/-1), `backend/tests/test_phase81_class_progress_integration.py`(modified +4/-3), `frontend/playwright.config.ts`(modified +4/-0)
  - run 50134915523 · `pull_request` · `docs/branch-auto-delete` · [`ec064a6cc`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/ec064a6ccf10be4a877e4e797d6d25c0a1ae1186) · docs: record branch auto-delete and the fixed date basis, sync with main 493c0ff · 결과 success · PR: [#27](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/27) docs: record branch auto-delete and the fixed date basis, sync with main 493c0ff
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/dfbd222d4cec48902a25acdd706fe2ad254fe27b...ec064a6ccf10be4a877e4e797d6d25c0a1ae1186): status `ahead`, ahead 8 / behind 0, 커밋 8건, 변경 파일 22개
    - 커밋: `8ad244fd4` test: expect the pause trigger's business day, not the runner's date; `ea6de8d4d` fix: use one business day (Korea) instead of the server's local date; `71ec19b8b` Merge pull request #28 from MyungjuKim0524/test/pause-trigger-business-date; `bab1a4c5e` test(e2e): run the browser in Korean time; `fbe15f4f1` Merge remote-tracking branch 'origin/main' into fix/business-day-clock; `493c0ff5f` Merge pull request #29 from MyungjuKim0524/fix/business-day-clock; `8703f9592` Merge remote-tracking branch 'origin/main' into docs/branch-auto-delete; `ec064a6cc` docs: record that the date basis is fixed (PR #28, #29) and sync with 493c0ff
    - 변경 파일: `AGENTS.md`(modified +1/-0), `README.md`(modified +2/-3), `backend/app/clock.py`(added +22/-0), `backend/app/modules/academics/service.py`(modified +9/-8), `backend/app/modules/analytics/service.py`(modified +8/-7), `backend/app/modules/auth/dependencies.py`(modified +3/-2), `backend/app/modules/learningops/repository.py`(modified +3/-3), `backend/app/modules/lesson_upload/service.py`(modified +2/-1), `backend/app/modules/message_operations/service.py`(modified +3/-2), `backend/scripts/seed_e2e.py`(modified +3/-2), `backend/tests/test_auth_rbac_integration.py`(modified +4/-3), `backend/tests/test_clock.py`(added +53/-0), `backend/tests/test_phase10_analytics_integration.py`(modified +5/-4), `backend/tests/test_phase115a_seed_demo.py`(modified +2/-2), `backend/tests/test_phase6a_learningops_integration.py`(modified +6/-6), `backend/tests/test_phase6b_staff_management_integration.py`(modified +2/-2), `backend/tests/test_phase71_stabilization_integration.py`(modified +17/-6), `backend/tests/test_phase7_academics_integration.py`(modified +2/-1), `backend/tests/test_phase81_class_progress_integration.py`(modified +4/-3), `docs/DEVELOPMENT_GUIDE.md`(modified +1/-0), `docs/DEVELOPMENT_HISTORY.md`(modified +9/-5), `frontend/playwright.config.ts`(modified +4/-0)

### 오너가 채울 칸
| 칸 | 값 |
|---|---|
| run_ref | `archive/50087821169@attempt1` (제안) |
| test_key | `tests.test_phase71_stabilization_integration::test_status_changes_outside_the_api_leave_dated_pauses` (규칙 경로가 읽은 값) |
| category | |
| root_cause_files | |
| expected_verdict | |
| evidence_links | |
| 메모 | |

## REAL-05 — run 50130672035

### 사실
- run: https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50130672035 · ROLE `FAIL` · 이벤트 `pull_request` · 브랜치 `fix/business-day-clock` · attempt 1 (최종 conclusion `failure`) · 시작 2026-12-17T18:49:42Z
- head: [`ea6de8d4d8edc3a8ef2a2cb017e07bd801585f5d`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/ea6de8d4d8edc3a8ef2a2cb017e07bd801585f5d) · 제목: fix: use one business day (Korea) instead of the server's local date
- head의 부모: `c71dd3c23`(REAL-03의 head)
- head가 속한 PR: [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29) fix: use one business day (Korea) instead of the server's local date (merged)
- job·단계 결과(run.json): Backend = success; E2E = failure (실패 단계: Run Playwright E2E against FastAPI + Vite + isolated PostgreSQL 17.6); Frontend = success
- JUnit 건수(tests/failed/skipped): backend pytest-postgres 141/0/0, pytest-unit 199/0/1 · e2e playwright 5/**1**/0 · frontend 123/0/0
- 규칙 판정(judge): **FAIL** · 규칙 경로 클러스터 1개
  - 실패 테스트 `test_key` = `workflows.spec.ts::Task 14-A2: 핵심 교육 업무 E2E (R20, R14) › 분석 화면에서 출결·성적 원본 기록으로 이동할 수 있다` (도구 playwright, 검사 playwright, 발생 1회)
- JUnit 실패 메시지(첫 줄): `expect(locator).toBeVisible() failed`
- 원본 증적: `evidence-archive/runs/50130672035/` (`ROLE.txt`, `run.json`, `log-attempt1.txt`, `log-failed.txt`, `artifacts/junit-*/*.xml`)
- 실패 테스트 파일: `frontend/e2e/workflows.spec.ts` (head에서 존재 확인: 예) · [head 시점 파일](https://github.com/MyungjuKim0524/AcademyMessageManager/blob/ea6de8d4d8edc3a8ef2a2cb017e07bd801585f5d/frontend/e2e/workflows.spec.ts)

### 이후 변경 (GitHub 읽기 전용 조회)
- 이 run 시작 이후 `frontend/e2e/workflows.spec.ts`를 바꾼 커밋: **0건** (이 파일을 바꾼 커밋 없음)
- archive에 있는 후속 run(아카이브 README "관련 후속 실행" 칸의 run 중 보관된 것) 과 head→후속 head 비교:
  - run 50131398334 · `pull_request` · `fix/business-day-clock` · [`bab1a4c5e`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/bab1a4c5e26f667046e38168d7751b11511f0aed) · fix: use one business day (Korea) instead of the server's local date · 결과 success · PR: [#29](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29) fix: use one business day (Korea) instead of the server's local date
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/ea6de8d4d8edc3a8ef2a2cb017e07bd801585f5d...bab1a4c5e26f667046e38168d7751b11511f0aed): status `ahead`, ahead 1 / behind 0, 커밋 1건, 변경 파일 1개
    - 커밋: `bab1a4c5e` test(e2e): run the browser in Korean time
    - 변경 파일: `frontend/playwright.config.ts`(modified +4/-0)

### 오너가 채울 칸
| 칸 | 값 |
|---|---|
| run_ref | `archive/50130672035@attempt1` (제안) |
| test_key | `workflows.spec.ts::Task 14-A2: 핵심 교육 업무 E2E (R20, R14) › 분석 화면에서 출결·성적 원본 기록으로 이동할 수 있다` (규칙 경로가 읽은 값) |
| category | |
| root_cause_files | |
| expected_verdict | |
| evidence_links | |
| 메모 | |

## REAL-06 — run 50690726798

### 사실
- run: https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50690726798 · ROLE `FAIL` · 이벤트 `push` · 브랜치 `main` · attempt 1 (최종 conclusion `failure`) · 시작 2026-12-20T22:48:33Z
- head: [`6369321c2c878409401b73f0347111388288c1cc`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/6369321c2c878409401b73f0347111388288c1cc) · 제목: Merge pull request #36 from MyungjuKim0524/docs/observability-results
- head의 부모: `c5b4d00e3`, `561449805`(BASE_BEFORE run 50690503493, success)
- head가 속한 PR: [#36](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/36) docs: observability experiment results, judgment (no gap) and A16 memo (merged)
- job·단계 결과(run.json): Frontend = failure (실패 단계: Frontend unit tests (Vitest)); Backend = success; E2E = success
- JUnit 건수(tests/failed/skipped): backend pytest-postgres 141/0/0, pytest-unit 212/0/1 · e2e 5/0/0 · frontend vitest 123/**1**/0
- 규칙 판정(judge): **FAIL** · 규칙 경로 클러스터 1개
  - 실패 테스트 `test_key` = `src/features/analytics/AnalyticsPage.test.tsx::AnalyticsPage > lists students who need attention with every reason, and opens their report` (도구 vitest, 검사 vitest, 발생 1회)
- JUnit 실패 메시지(첫 줄): `Unable to find an element with the text: 2026-08-21 ~ 2026-11-20 기록에서 판단. This could be because the text is broken up by multiple elements. …`
- 원본 증적: `evidence-archive/runs/50690726798/` (`ROLE.txt`, `run.json`, `log-attempt1.txt`, `log-failed.txt`, `artifacts/junit-*/*.xml`)
- 실패 테스트 파일: `frontend/src/features/analytics/AnalyticsPage.test.tsx` (head에서 존재 확인: 예) · [head 시점 파일](https://github.com/MyungjuKim0524/AcademyMessageManager/blob/6369321c2c878409401b73f0347111388288c1cc/frontend/src/features/analytics/AnalyticsPage.test.tsx)

### 이후 변경 (GitHub 읽기 전용 조회)
- 이 run 시작 이후 `frontend/src/features/analytics/AnalyticsPage.test.tsx`를 바꾼 커밋: **1건**
  - [`64554ec4e`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/64554ec4e9201bf47226007e8ad20b31e9800178) 2026-12-20T23:48:53Z test(analytics): wait for the watch-list window text instead of reading it at once — [#37](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/37)
- archive에 있는 후속 run(아카이브 README "관련 후속 실행" 칸의 run 중 보관된 것) 과 head→후속 head 비교:
  - run 50697575519 · `pull_request` · `fix/analytics-test-race` · [`64554ec4e`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/64554ec4e9201bf47226007e8ad20b31e9800178) · test(analytics): wait for the watch-list window text instead of reading it at once · 결과 success · PR: [#37](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/37) test(analytics): wait for the watch-list window text instead of reading it at once
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/6369321c2c878409401b73f0347111388288c1cc...64554ec4e9201bf47226007e8ad20b31e9800178): status `ahead`, ahead 1 / behind 0, 커밋 1건, 변경 파일 1개
    - 커밋: `64554ec4e` test(analytics): wait for the watch-list window text instead of reading it at once
    - 변경 파일: `frontend/src/features/analytics/AnalyticsPage.test.tsx`(modified +2/-1)
  - run 50698024867 · `push` · `main` · [`e4f0b0414`](https://github.com/MyungjuKim0524/AcademyMessageManager/commit/e4f0b04147b67f75a2a9cf8da4b9f8b414d23171) · Merge pull request #37 from MyungjuKim0524/fix/analytics-test-race · 결과 success · PR: [#37](https://github.com/MyungjuKim0524/AcademyMessageManager/pull/37) test(analytics): wait for the watch-list window text instead of reading it at once
    - [compare](https://github.com/MyungjuKim0524/AcademyMessageManager/compare/6369321c2c878409401b73f0347111388288c1cc...e4f0b04147b67f75a2a9cf8da4b9f8b414d23171): status `ahead`, ahead 2 / behind 0, 커밋 2건, 변경 파일 1개
    - 커밋: `64554ec4e` test(analytics): wait for the watch-list window text instead of reading it at once; `e4f0b0414` Merge pull request #37 from MyungjuKim0524/fix/analytics-test-race
    - 변경 파일: `frontend/src/features/analytics/AnalyticsPage.test.tsx`(modified +2/-1)

### 오너가 채울 칸
| 칸 | 값 |
|---|---|
| run_ref | `archive/50690726798@attempt1` (제안) |
| test_key | `src/features/analytics/AnalyticsPage.test.tsx::AnalyticsPage > lists students who need attention with every reason, and opens their report` (규칙 경로가 읽은 값) |
| category | |
| root_cause_files | |
| expected_verdict | |
| evidence_links | |
| 메모 | |

## 케이스 사이의 사실 관계
- REAL-01 head `6bd1e28`은 PR #21의 병합 커밋이고 부모가 REAL-02의 head `9db7769`다. 두 run에서 같은 `test_key`가 실패했다(REAL-02는 attempt 1만 실패, attempt 2 통과; REAL-01은 attempt 1 하나).
- REAL-03 head `c71dd3c`는 PR #26의 병합 커밋이다. REAL-04(`dfbd222`)와 REAL-05(`ea6de8d`)는 모두 `c71dd3c`를 부모로 한다. REAL-03과 REAL-04는 같은 `test_key`가 실패했다.
- REAL-05의 head `ea6de8d`는 PR #29의 커밋이고, 위 REAL-03·04 표의 `ea6de8d` 커밋(`backend/tests/test_phase71_stabilization_integration.py`를 바꾼 3건 중 하나)과 같다.

## 오너 작업 순서 제안
1. 요약 표로 6건의 run·head를 확인한다. REAL-01·02는 같은 테스트(같은 시기), REAL-03·04도 같은 테스트다.
2. 케이스마다 원본 증적(`log-failed.txt`, JUnit)을 읽고 실패 테스트를 확인한다.
3. 후속 변경(위 "이후 변경")과 후속 run 결과를 근거로 분류와 원인 파일을 정한다. 근거 링크(PR·커밋·문서)를 `evidence_links`에 적는다.
4. 정한 값을 `gt-v1.jsonl`의 REAL 행 6개로 옮긴다(`labeled_by`, `labeled_at` 포함). 교차 검토 묶음(`review-packet.md`)의 REAL 표에 같은 값을 넣는다.
