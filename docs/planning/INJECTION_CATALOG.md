# 주입 카탈로그 (GT-INJ)

버전: 0.4 **초안(DRAFT, 동결 전)** | 연결: EVALUATION_PLAN §2·§6, DEC-010, DEC-016, PRD AC-049, TASKS T-202, FU-007
상태: 27건 모두 채움(OWNER 18건 + INDEPENDENT 9건). 독립 설계 9건은 1차 실현 가능성 검토(코드 읽기)를 거쳤다. T-203~205(`eval/injection_runs.batch1~3.*`)에서 lab fork 주입·CI 실행을 했고, FU-007(`eval/injection_runs.followup.*`)에서 P03을 재설계해 재주입하고(v2, MATCH) P04 예상 실패를 실측으로 고쳤으며 F02·F03 평가용 증적 run을 만들었다. 이 문서의 "예상 실패"는 설계 시점의 예측이고, 실측과 다르면 비고에 실측을 따로 적는다(예상 목록을 실측에 맞춰 바꾸지 않는다).

## 1. 기준
- SUT: `MyungjuKim0524/AcademyMessageManager` (읽기 전용). 설계 기준 커밋 `917063702718fba9f9b5342a3b4e7bc0f2750cc7` (main, 2026-12-22).
- 모든 주입은 승인된 lab fork의 실험 브랜치에서만 하고 병합하지 않는다(DEC-010). 경로는 SUT 저장소 기준 상대 경로다.
- 이 문서의 `split`(dev/test)은 동결 시 분류별 층화로 정한다(미배정). 라벨 파일(`eval/labels/gt-v1.jsonl`)의 `case_id`는 `id`와 같게 쓴다.

## 2. 분류별 할당량

| 분류 | 전체 | 이 세션(OWNER) | 독립 설계(INDEPENDENT) | 독립 자리 ID |
|---|---|---|---|---|
| PRODUCT_DEFECT | 8 | 5 (P01~P05) | 3 | P06~P08 |
| TEST_DEFECT | 8 | 5 (T01~T05) | 3 | T06~T08 |
| ENVIRONMENT | 4 | 3 (E01~E03) | 1 | E04 |
| FLAKY | 3 | 2 (F01~F02) | 1 | F03 |
| NOT_RUN | 4 | 3 (N01~N03) | 1 | N04 |
| **합계** | **27** | **18** | **9** | |

OWNER 18건은 §4, 독립 9건은 §5에 있다. 27건 모두 채웠고 분류별 건수는 EVALUATION_PLAN §2 값과 일치한다(PRODUCT 8, TEST 8, ENVIRONMENT 4, FLAKY 3, NOT_RUN 4 / 독립 3·3·1·1·1).

**dev/test 분할 규칙(결정 2, 2026-12-23, 오너)**: 일부 겹치는 쌍 P06–P05, N04–N02, F03–F01은 각 쌍을 같은 split에 둔다(다른 split에 나뉘면 dev 튜닝이 사실상 test를 튜닝하게 되므로). 분할 자체는 T-206에서 만들고 이 문서는 규칙만 정한다.

## 3. 항목 형식 (카탈로그 형식 v0.1, 확정 2026-12-22 오너)
`eval/injection_brief.md` §5와 같은 필드를 쓰되, 표로 요약한다. 이 필드 구성을 **카탈로그 형식 v0.1**로 확정한다. 변경은 동결 전에 오너 승인으로만 한다.

| 필드 | 뜻 |
|---|---|
| `id` / `category` / `authored_by` | 항목 ID, 정답 분류, `OWNER` 또는 `INDEPENDENT` |
| 주입 위치 | 수정할 파일과 변경 내용(전 → 후). `root_cause_files`는 근본 원인 파일 |
| `run_mode` | `single` 또는 `repeat`(FLAKY, 재실행 필요) |
| 예상 실패 | CI job·단계, 실패 테스트, `ci_conclusion`(failure/success), 대표 메시지 |
| 실현 가능성 근거 | 의도한 분류가 증적에 드러나는 이유(읽은 코드 근거), 부수 실패 가능성, `verified_by`. 기준은 "CI가 그 분류로 실패한다"가 아니라 "의도한 분류가 증적에 드러난다"이다. NOT_RUN은 CI 결론이 success여도 정상 항목이며 기대 판정은 NOT_RUN이다(결정 Q-1) |
| `feasibility_history` | 실현 가능성 검토에서 재설계 요청과 결과(OWNER 항목은 E01 재설계 외에는 비어 있음, 독립 항목은 §5) |

공통 근거(SUT CI): `backend` job은 ruff → 생성 문서 검사 → 단위 테스트(`-m "not postgres"`) → alembic → 통합 테스트(`-m postgres`) → 필수 모듈 실행 검증 순이고, 앞 단계가 실패하면 뒤 단계는 건너뛴다. `frontend`·`e2e`는 별도 job이다. 라우트·스키마·모델을 바꾸면 생성 문서 검사가 실패하므로 PRODUCT 주입은 값·조건 변경으로 한정한다.

## 4. OWNER 설계분 (18건, `authored_by=OWNER`)

### 4-1. PRODUCT_DEFECT (5)

| id | INJ-P01 |
|---|---|
| 제목 | 출석률 분모에서 인정결석을 빼지 않음 |
| 주입 위치 | `backend/app/modules/analytics/service.py` `with_rates()`: `counts["recorded"] - counts["excused"]` → `counts["recorded"]` (root_cause 동일) |
| run_mode | single |
| 예상 실패 | backend / "Backend PostgreSQL 17.6 integration tests", `tests/test_phase10_analytics_integration.py::test_class_attendance_counts_match_hand_calculation`(기대 80.0, 실제 66.7) 외 같은 정의를 쓰는 출석률 검증 테스트. ci_conclusion=failure |
| 실현 가능성 근거 | 해당 테스트가 `attendance_rate == 80.0 # (5+3)/(12-2)`를 직접 단언한다. 변경은 `with_rates` 한 곳이고 route·schema 불변이라 ruff·생성 문서·단위 테스트는 통과한다(단위 테스트는 `-m "not postgres"`). 같은 함수 결과를 쓰는 학생별 출석 테스트가 함께 깨질 수 있으나 원인은 같다. verified_by=code_reading. 프런트 Vitest는 API 모킹이라 영향 없음 |

| id | INJ-P02 |
|---|---|
| 제목 | 분모 0일 때 N/A(None) 대신 0% 반환 |
| 주입 위치 | `backend/app/modules/analytics/service.py` `rate()`: `if denominator <= 0: return None` → `return Decimal("0.0")` |
| run_mode | single |
| 예상 실패 | backend / 통합 테스트 단계, `test_empty_period_returns_zero_counts_and_no_rates`(비율이 None이어야 함) 및 분모 0 학생 행 검증 테스트. ci_conclusion=failure |
| 실현 가능성 근거 | 모듈 docstring이 "분모 0은 None(N/A), 0%가 아님"을 규정하고 해당 테스트가 `no_rates`를 단언한다. 한 줄 변경, 타입 힌트(`Decimal \| None`) 위반 없음(ruff 통과). 다른 호출처(`entry_rate`)도 영향받아 함께 실패할 수 있으나 같은 원인이다. verified_by=code_reading |

| id | INJ-P03 |
|---|---|
| 제목 | 담당 반 목록에서 배정 직원 일치 조건 제거(다른 직원의 배정으로 반이 노출) |
| 주입 위치 | `backend/app/modules/learningops/repository.py` `LearningOpsRepository.classrooms_for_principal()`: 비관리자용 JOIN 조건에서 `ClassroomStaffAssignment.staff_user_id == user_id` 한 줄(기준 `7b9beaa` 126행)을 삭제한다. `role`·유효 기간 조건은 유지한다. `user_id` 인자는 남아 사용되지 않는다(ruff 규칙 E,F,I,UP,B에 해당 없음). root_cause_files=위 파일. 이 함수는 `learningops/service.py:563`(GET /api/classrooms)과 `message_operations/repository.py:36 visible_classrooms` → `service.py:241 summary`·`:268 todo`가 지난다 |
| run_mode | single |
| 예상 실패 | backend / "Backend PostgreSQL 17.6 integration tests", **정확히 2건**: `tests/test_phase9_message_operations_integration.py::test_scope_rbac_idor_csrf_and_revocation`(373행 `hidden["classrooms"] == [] and hidden["totals"]["total"] == 0`, 미배정 `teacher2`가 `teacher`의 배정 때문에 A반을 본다)와 `::test_dashboard_todo_lists_unfinished_notices_per_class_lesson_by_urgency`(456행 `login("assistant2").get(todo).json()["items"] == []`). ci_conclusion=failure. 나머지 job과 testcase는 기준 run과 동일 |
| 실현 가능성 근거 | 두 테스트는 공유 fixture(`test_phase7_academics_integration.py` `world`: A반에 `teacher`(TEACHER)·`assistant`(ASSISTANT)만 배정, `teacher2`·`assistant2`는 미배정)에서 미배정 직원의 목록이 비어야 함을 단언한다. 같은 역할의 다른 직원이 배정돼 있으면 조건 삭제 후 A반이 보인다. 접근 검사(`can_access_classroom`)는 바꾸지 않으므로 `/api/classrooms/{id}/...` 계열 403 단언은 그대로 통과한다(그래서 범위가 2건으로 좁다). GET /api/classrooms 목록을 비관리자로 단언하는 다른 테스트(`test_phase6a` 350행, `test_phase6b` 266·274행)는 한 직원만 있거나 배정이 없어 영향이 없다. 단위 테스트(`-m "not postgres"`)·생성 문서·프런트 Vitest(API 모킹)는 이 함수를 쓰지 않는다. e2e는 `teacher1`이 B반 URL에 접근해도 학생 목록 API가 403이라 `student_b` 이름이 보이지 않아 통과할 것으로 예상(불확실). verified_by=code_reading → 실측(FU-007, run 51320933198): 예상과 동일 2건, 나머지 기준과 동일(MATCH) |
| feasibility_history | 재설계 1회(2026-12-23, 오너 승인). 이전 설계(v1): `backend/app/modules/auth/dependencies.py` `require_classroom_access()`의 `ClassroomStaffAssignment.staff_user_id == principal.user_id` 조건 삭제(주입 브랜치 `inj/INJ-P03`, `ad08cb6`, run 51308686737). 예상 실패는 `test_roles_csrf_and_classroom_scope_are_enforced`, `test_scope_rbac_idor_csrf_and_revocation`이었다. **실측 MISMATCH**: run 전체 success, 4개 JUnit이 기준과 동일. 사유: 이 함수의 호출처가 `app/main.py:131` 한 곳(클래스 이름 기반 구경로)뿐이고, 그 경로를 지나는 테스트(`/api/messages/preview`)는 B반에 배정이 없어 조건을 빼도 403이 유지된다. 두 테스트가 검증하는 분반 검사는 다른 함수(`can_access_classroom`)를 쓴다. v1 브랜치는 재현용으로 보존한다 |
| 비고 | 분류(PRODUCT_DEFECT)와 주제(권한·범위) 유지. P04(CSRF, `require_csrf`)·독립 P06~P08과 파일·함수·메커니즘이 모두 다르다. 실측 1회로 확정(v3 재설계 없음) |

| id | INJ-P04 |
|---|---|
| 제목 | CSRF 검증 우회 |
| 주입 위치 | `backend/app/modules/auth/dependencies.py` `require_csrf()`: 쿠키·헤더·세션 해시 비교 조건 전체를 제거하고 `return principal` |
| run_mode | single |
| 예상 실패 | backend / "Backend PostgreSQL 17.6 integration tests", **실측 15건**(같은 원인): CSRF 검증 우회로 "403을 기대했으나 2xx/400을 받음"(`assert 200 == 403` 계열). 목록(출처: T-204 run 51308706037의 `pytest-postgres.xml`, `eval/injection_runs.batch2.*`): `test_auth_rbac_integration::test_roles_csrf_and_classroom_scope_are_enforced`, `test_phase114b_runtime_account::test_password_change`, `::test_admin_reset_code_flow`, `test_phase6a_learningops_integration::test_admin_flow_scope_privacy_csrf_and_concurrent_duplicate`, `::test_admin_manages_classes_and_registers_a_student_with_a_class`, `test_phase6b_staff_management_integration::test_admin_staff_lifecycle_security_and_session_revocation`, `::test_staff_deletion_keeps_history_and_removes_unused_accounts`, `test_phase7_academics_integration::test_lesson_management_and_permissions`, `test_phase81_class_progress_integration::test_assistant_starts_todays_lesson_idempotently_and_records_attendance`, `test_phase81_lesson_upload_integration::test_confirm_saves_data_resolves_students_and_creates_drafts`, `test_phase8_notifications_integration::test_bulk_drafts_are_idempotent_and_skip_blocked_students`, `::test_mock_send_is_idempotent_and_never_touches_the_network`, `::test_admin_updates_guardian_contact_and_drafts_notice_it`, `::test_class_batch_skips_changed_messages_and_respects_access`, `test_phase9_message_operations_integration::test_manual_retry_keeps_history_and_is_idempotent`. ci_conclusion=failure. 단위·프런트·e2e는 기준과 동일 |
| 실현 가능성 근거 | 설계 시점에는 이름에 `csrf`가 있는 세 테스트가 토큰 누락·불일치 요청의 403을 단언할 것으로 추정했다(본문 단언 미확인). 미사용 import(`hmac`, `token_digest`)가 생기면 ruff F401이 먼저 실패해 분류가 흐려지므로 **주입 시 import를 유지하거나 `_ = (hmac, token_digest)` 식으로 사용 흔적을 남겨야 한다**. verified_by=code_reading → 실측(T-204, FU-007에서 갱신): ruff 통과(F401 없음). 실패는 15건으로 설계 시점 3건보다 넓다. 원인이 같고 서명이 같으며 분류는 증적에 드러난다(PARTIAL). 설계 시점 3건 중 `test_scope_rbac_idor_csrf_and_revocation`은 **통과했다**(실측). 코드 읽기(FU-007): 그 테스트 본문(`test_phase9_message_operations_integration.py` 358~415행 부근)에는 CSRF 토큰을 빼거나 틀리게 보내는 요청이 없어 우회가 단언에 걸리지 않는다. 이름만 보고 "본문 단언은 미확인"인 채 예상한 것이 빗나간 추정이었다. 분류(PRODUCT_DEFECT)와 주입은 바꾸지 않았고 재주입하지 않았다 |

| id | INJ-P05 |
|---|---|
| 제목 | `business_today()`가 서버 로컬 날짜(`date.today()`)를 사용 |
| 주입 위치 | `backend/app/clock.py` `business_today()`: 본문을 `return date.today()`로 교체(`datetime`·`UTC` import는 유지해 ruff F401 회피) |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", `tests/test_clock.py::test_the_business_day_changes_at_15_utc`, `::test_any_timezone_gives_the_same_korean_day`, `::test_app_code_does_not_use_the_servers_local_date`(`app/` 전체에서 `date.today()` 호출을 AST로 찾으므로 주입 자체를 잡음). ci_conclusion=failure |
| 실현 가능성 근거 | 전달한 `now`를 무시하므로 고정 시각 단언 테스트가 날짜와 무관하게 깨진다. 단위 단계에서 실패하므로 통합 테스트는 실행되지 않는다(분류 목적상 문제 없음). AST 가드 테스트는 `app/**/*.py` 전체를 검사하는 것을 확인했다(`clock.py`도 대상). 그래서 실패 테스트 3건이 모두 같은 원인이다. verified_by=code_reading |

### 4-2. TEST_DEFECT (5)

| id | INJ-T01 |
|---|---|
| 제목 | 출석률 기대값 오기 |
| 주입 위치 | `backend/tests/test_phase10_analytics_integration.py` `test_class_attendance_counts_match_hand_calculation`: `assert s["attendance_rate"] == 80.0` → `85.0` (root_cause: 같은 테스트 파일) |
| run_mode | single |
| 예상 실패 | backend / 통합 테스트 단계, 위 테스트 1건만. ci_conclusion=failure |
| 실현 가능성 근거 | 제품 코드 불변, 같은 값을 다른 테스트가 단언하는지만 확인하면 된다(해당 줄은 이 테스트 내부). 같은 파일의 나머지 테스트 불변. verified_by=code_reading. P01과 같은 테스트를 쓰므로 한 run 쌍에 둘이 겹치지 않게 별도 브랜치로 배치 |

| id | INJ-T02 |
|---|---|
| 제목 | Playwright 선택자 오류(버튼 이름 오기) |
| 주입 위치 | `frontend/e2e/workflows.spec.ts`: `getByRole('button', { name: '확정·초안 생성' })` → `'확정 초안 생성'` |
| run_mode | single |
| 예상 실패 | e2e / "Run Playwright E2E ...", 해당 spec의 "엑셀 미리보기·확정 후 ..." 테스트, 클릭 대상 locator 타임아웃(`expect`/action timeout). ci_conclusion=failure |
| 실현 가능성 근거 | e2e job은 workers=1, retries=0이라 첫 실패가 그대로 기록된다. 한 테스트 안에서 이후 단계가 중단되므로 같은 test 하나만 실패(다른 spec은 독립 시드 상태에 의존하지 않음을 확인 필요 — 이 spec이 DB 상태를 바꾸는 점이 위험). verified_by=code_reading |

| id | INJ-T03 |
|---|---|
| 제목 | 과거로 고정된 날짜 기대값 |
| 주입 위치 | `backend/tests/test_clock.py` `test_the_default_is_now_in_korea`: 비교 대상을 `before <= value <= after` → `value == date(2026, 12, 17)` |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", 위 테스트 1건. ci_conclusion=failure |
| 실현 가능성 근거 | 제품 코드 불변. 기준 날짜가 과거이므로 주입 이후 실행하는 모든 날짜에서 실패한다(이 설계에서는 "고정 날짜 fixture"가 반드시 어긋난다). 다른 테스트는 `business_today(now)` 인자를 쓰므로 영향 없음. verified_by=code_reading |

| id | INJ-T04 |
|---|---|
| 제목 | 형태가 틀린 mock 응답 |
| 주입 위치 | `frontend/src/features/analytics/AnalyticsPage.test.tsx`: 출석 분석 mock(`getAttendance`) 응답에서 `students`를 배열이 아닌 객체로 바꿈. 타입 불일치로 `tsc -b`가 실패하지 않도록 `as unknown as api.AttendanceAnalytics` 단언 사용 |
| run_mode | single |
| 예상 실패 | frontend / "Frontend unit tests (Vitest)", 출석 화면을 렌더링하는 테스트 몇 건(`students.map` 등 TypeError 또는 빈 렌더). ci_conclusion=failure |
| 실현 가능성 근거 | 컴포넌트는 변경하지 않고 mock만 바꾼다. 실패하는 테스트 수와 오류 형태(런타임 TypeError vs 단언 실패)는 컴포넌트 코드를 아직 읽지 않아 불확실하다(미검증). `tsc`는 `src` 전체(테스트 포함)를 검사하므로 단언 없이는 build 단계에서 실패한다. verified_by=code_reading, 위험 중간 |

| id | INJ-T05 |
|---|---|
| 제목 | 기대 메시지 문자열 오타(테스트 데이터 오타) |
| 주입 위치 | `backend/tests/test_phase81_workbook_parser.py` `test_blocks_students_scores_and_validation`: `"'어휘' 점수 'x'를 숫자로 읽을 수 없습니다"` → `"... 읽을수 없습니다"` |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", 위 테스트 1건(`assert ... in s3.issues`). ci_conclusion=failure |
| 실현 가능성 근거 | 이 테스트는 DB 없이 실행되는 파서 단위 테스트이고 제품 코드는 불변이다. 다른 테스트는 이 문자열을 쓰지 않는다(파일 내 검색 기준, 다른 파일은 미검색). verified_by=code_reading |

### 4-3. ENVIRONMENT (3)

| id | INJ-E01 |
|---|---|
| 제목 | backend job의 PostgreSQL 서비스 컨테이너 이미지 태그가 존재하지 않음 |
| 주입 위치 | `.github/workflows/ci.yml:23` (`jobs.backend.services.postgres.image`): `postgres:17.6-alpine` → `postgres:17.99-alpine`. **23행만** 바꾼다(같은 문자열이 e2e job 205행에도 있으나 건드리지 않는다). root_cause_files=`.github/workflows/ci.yml` |
| run_mode | single |
| 예상 실패 | backend / 서비스 컨테이너 초기화 단계("Initialize containers", 사용자 단계 시작 전). 이미지 pull 실패(`manifest for postgres:17.99-alpine not found` 계열). 모든 사용자 단계가 실행되지 않음. ci_conclusion=failure |
| 실현 가능성 근거 | `ci.yml:21-23`이 backend 서비스 이미지를 정의하고 사용자 단계(`steps:` 36행~)는 서비스가 기동된 뒤에 시작하므로, 존재하지 않는 태그면 job이 첫 단계 전에 실패한다. 실패 원인이 코드·테스트·의존성 해석이 아니라 CI 인프라(컨테이너 레지스트리 이미지)다. 코드·테스트·생성 문서는 건드리지 않아 ruff·생성 문서 검사와 무관하다(단계 자체가 실행되지 않음). frontend·e2e job은 별도 job이며 e2e 이미지(205행)는 그대로라 영향이 없다. verified_by=code_reading. 위험: 오류 문구와 증적에 남는 단계 이름은 lab 확인 필요(미검증), 사용자 단계가 모두 없어 JUnit 아티팩트도 없다 |
| 다른 ENVIRONMENT 항목과 다른 점 | E02(환경변수 계층)·E03(pip 패키지 버전, 의존성 해석 계층)·독립 E04(호스트 포트 매핑, 네트워크 계층)와 파일 위치(23행 vs 29행)와 메커니즘(이미지 pull)이 모두 다르다. E03과 "존재하지 않는 버전" 계열이지만 pip 해석이 아니라 컨테이너 이미지 레이어다 |
| 변경 이력 | 최초 설계(포트 매핑 55432→55433, ci.yml:29)는 독립 E04와 완전히 같아 **독립 E04와 완전 중복이라 재설계(2026-12-23, DEC-016 편향 점검 신호로 기록)**. 독립 E04는 그대로 유지 |

| id | INJ-E02 |
|---|---|
| 제목 | 필수 환경변수 누락 |
| 주입 위치 | `.github/workflows/ci.yml` `backend` job의 "Run Alembic migrations" 단계 env에서 `ACADEMY_DB_TEST_MODE: "1"` 제거 |
| run_mode | single |
| 예상 실패 | backend / "Run Alembic migrations ...", `UnsafeDatabaseError: test 모드에는 ACADEMY_DB_TEST_MODE=1이 필요합니다.` ci_conclusion=failure |
| 실현 가능성 근거 | `alembic/env.py`가 `require_database_url()`을 호출하고 `validate_test_database_url()`이 `ACADEMY_DB_MODE=test`일 때 이 변수를 요구함을 코드에서 확인했다. 코드 불변. 같은 job의 이후 단계 env는 건드리지 않으나 앞 단계 실패로 건너뜀. verified_by=code_reading |

| id | INJ-E03 |
|---|---|
| 제목 | 존재하지 않는 패키지 버전 고정 |
| 주입 위치 | `backend/pyproject.toml`: `"fastapi==0.168.3"` → `"fastapi==0.168.99"`(root_cause: `backend/pyproject.toml`) |
| run_mode | single |
| 예상 실패 | backend와 e2e / "Install backend dependencies (pinned by ci-constraints.txt)", pip 해석 실패(`No matching distribution` 또는 제약 파일과 충돌). ci_conclusion=failure |
| 실현 가능성 근거 | 설치 단계가 `-e ".[dev]"`로 `pyproject.toml`을 읽고 제약 파일과 함께 해석하므로 존재하지 않는 버전은 실패한다. 오류 문구는 "No matching" 또는 "conflicting" 중 하나로 갈릴 수 있다(미검증). frontend job은 영향 없음. 두 job에서 동시에 실패해도 원인은 같다. verified_by=code_reading |

### 4-4. FLAKY (2) — 재실행 필요(run attempt 간 결과가 달라야 함)

| id | INJ-F01 |
|---|---|
| 제목 | 첫 시도에만 실패하는 시드 기반 확률 실패 |
| 주입 위치 | 새 테스트 `backend/tests/test_probe_seed.py`(단위, DB 불필요): `random.Random(int(os.environ.get("GITHUB_RUN_ATTEMPT", "1")))`로 만든 값이 임계 이하일 때 실패하도록 작성. 임계는 사전에 로컬에서 attempt 1은 실패, 2는 통과하는 값으로 고정 |
| run_mode | repeat |
| repeat | 같은 SHA로 `gh run rerun --failed`를 최소 2회(시도 1 실패 → 시도 2 통과 기록) |
| 예상 실패 | backend / "Backend unit tests (no DB)", 시도 1 failure, 시도 2 success. 코드 변경이 없는 재실행이므로 FLAKY |
| 실현 가능성 근거 | `GITHUB_RUN_ATTEMPT`는 러너가 항상 제공하고 JUnit 아티팩트 이름에도 쓰인다(`junit-backend-${{ github.run_attempt }}`). 시드가 attempt로 정해지므로 결과가 재현되고(프로젝트 평가 재현성) 확률은 설계값이다. 새 파일은 ruff 규칙(E,F,I,UP,B)을 지켜야 한다. verified_by=code_reading. 위험: "재실행하면 통과"는 시드 설계에 의한 것이라 실제 환경 비결정성과는 다르다(한계로 기록) |
| 한계 | 설계된 흔들림이며 실제 비결정성을 대표하지 않는다(결정 Q-3). 결과는 시드로 재현되므로 "재실행하면 통과"는 환경 요인이 아니라 설계값이다. 실제 경쟁 조건은 F02다 |

| id | INJ-F02 |
|---|---|
| 제목 | 대기 없는 스레드 경쟁 |
| 주입 위치 | 새 테스트 `backend/tests/test_probe_race.py`(단위): 백그라운드 스레드가 `time.sleep(0.01)` 뒤 플래그를 세우고, 메인 스레드는 `time.sleep(0.01)` 뒤 즉시 단언(`join` 없음) |
| run_mode | repeat |
| repeat | 같은 SHA 재실행 6회(예상 실패 비율 약 30~60%, 실제 비율은 T-205에서 측정해 기록). **비율 측정 run**: T-205 run `51313314319`(전체 재실행 6회, 관측 실패 2 / 통과 4 = 33%). **증적 run**: FU-007 run `51321541592`(닫힌 PR #28을 다시 열어 새 run을 받음. attempt 1 실패 → `gh run rerun --failed` → attempt 2 통과, 최종 run.conclusion=success, `junit-backend-1`·`junit-backend-2` 보존). 같은 PR을 처음 다시 열었을 때의 run `51320982821`은 attempt 1이 통과해 기록만 하고 증적으로 쓰지 않았다 |
| 예상 실패 | backend / "Backend unit tests (no DB)", 시도에 따라 `assert flag` 실패 또는 통과 |
| 비고 | 실제 경쟁 조건에 의한 비결정성은 이 항목(F02)이 대표한다(결정 Q-3) |
| 실현 가능성 근거 | 두 sleep의 길이가 같아 스케줄링 지터로 결과가 갈린다. 러너 부하에 따른 비율은 사전에 알 수 없어 **측정 전에는 실패율을 장담하지 않는다**. 모든 시도가 같은 결과면 이 항목은 교체한다(재설계 사유로 기록). verified_by=code_reading → 실측(T-205·FU-007): 측정 run에서 6회 중 2회 실패(33%)로 교체 불필요(MATCH). 표본이 작아 비율의 신뢰구간은 넓다 |

### 4-5. NOT_RUN (3)

| id | INJ-N01 |
|---|---|
| 제목 | e2e job 비활성화 |
| 주입 위치 | `.github/workflows/ci.yml` `e2e:` job에 `if: false` 추가 |
| run_mode | single |
| 예상 실패 | e2e job이 skipped. **ci_conclusion=success**(run 전체는 통과, e2e 증적 없음). 기대 판정 NOT_RUN |
| 실현 가능성 근거 | 조건이 거짓이면 job이 시작되지 않고 run 결론은 success가 된다(GitHub Actions 동작). 의도한 분류(NOT_RUN)는 "필수 검사가 실행되지 않음"으로 증적에 드러난다(run의 e2e job 상태 skipped, e2e 단계·JUnit 아티팩트 없음). 결정 Q-1에 따라 CI success여도 정상 항목이다. verified_by=code_reading |

| id | INJ-N02 |
|---|---|
| 제목 | 필수 PostgreSQL 모듈 전체 skip |
| 주입 위치 | `backend/tests/test_auth_rbac_integration.py`: 기존 `pytestmark = pytest.mark.postgres`를 `pytestmark = [pytest.mark.postgres, pytest.mark.skip(reason="...")]`로 변경 |
| run_mode | single |
| 예상 실패 | backend / "Verify required PostgreSQL test modules actually ran", `::error::No executed (non-skipped) PostgreSQL test in required module(s): tests/test_auth_rbac_integration.py`. 앞 단계는 통과. ci_conclusion=failure |
| 실현 가능성 근거 | 워크플로 스크립트가 `REQUIRED_MODULES`에 이 파일을 두고 skipped가 아닌 testcase 0건이면 실패한다. skip은 JUnit에 `<skipped>`로 기록되므로 조건에 정확히 해당한다. 다른 테스트 불변(해당 파일 테스트만 건너뜀). verified_by=code_reading |

| id | INJ-N03 |
|---|---|
| 제목 | 테스트 파일 이름 변경으로 미수집 |
| 주입 위치 | `backend/tests/test_phase10_analytics_integration.py` → `backend/tests/phase10_analytics_integration.py`(필수 모듈 목록에 없는 파일) |
| run_mode | single |
| 예상 실패 | backend 전 단계 통과, 해당 파일의 테스트가 JUnit에서 사라짐. **ci_conclusion=success**. 기대 판정 NOT_RUN |
| 실현 가능성 근거 | pytest 기본 수집 규칙(`test_*.py`)에서 벗어나 수집되지 않는다. 이 파일은 필수 모듈이 아니므로 CI는 통과한다. 파일 이름 변경이라 import 오류는 없으나, 다른 테스트가 이 모듈을 import하면 깨질 수 있다(검색 필요, 미검증). 의도한 분류(NOT_RUN)는 JUnit에서 해당 파일의 테스트가 사라진 것으로 드러난다. 다만 증적만으로 "미수집"을 판정하려면 기준 run과의 테스트 수 비교가 필요하다(드러남의 근거가 이 비교에 의존함을 한계로 둔다). 결정 Q-1에 따라 CI success여도 정상 항목이다. verified_by=code_reading |

## 5. INDEPENDENT 설계분 (9건, `authored_by=INDEPENDENT`)
- **설계자**: 다른 계열 에이전트(Codex), 2026-12-22, 요청서(`eval/injection_brief.md`) sha256 `3d5772bd890fef3ae7118dec6495f3dde25485a85b78e58cc6a1bede302ebe98`.
- **원문 보존**: `eval/injection_designs_independent.v1.md` (sha256 `12b87f56c48f1c2c20a8f2e5d8b686a2ac57db5d2b64129801ccaaa01cf99e9c`). 아래는 카탈로그 형식 v0.1로 옮긴 것이며 설계 내용(대상 파일, 변경, 분류, 기대 실패)은 바꾸지 않았다.
- **feasibility_history(공통)**: 1차 실현 가능성 검토(코드 읽기, 2026-12-22, 별도 검토 세션). 재설계 요청 없음(RETURN 0). 판정은 항목별로 적는다(PASS 6, PASS_WITH_NOTE 3). 모든 항목 verified_by=code_reading이며 실제 CI 확인은 T-203~205에서 한다.
- 기준 커밋 `9170637`에서 각각 한 건만 적용한다고 가정한다.

| id | INJ-P06 |
|---|---|
| 제목 | 시간대 없는 입력을 UTC로 간주 |
| 주입 위치 | `backend/app/clock.py:21`: `raise ValueError("business_today needs a timezone-aware datetime")` → `moment = moment.replace(tzinfo=UTC)` |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", `tests/test_clock.py::test_a_naive_datetime_is_refused`, `Failed: DID NOT RAISE <class 'ValueError'>`. ci_conclusion=failure |
| 실현 가능성 근거 | naive 분기를 지나는 호출은 이 테스트뿐이고 `UTC`는 이미 import돼 ruff F401이 없다. 검토 보정: 설계자 risks의 "다른 호출자 영향"은 CI에서 생기지 않는다(app 호출부는 모두 인자 없이 호출해 기본값 `datetime.now(UTC)` 사용). verified_by=code_reading |
| feasibility_history | 1차 검토 PASS, 재설계 요청 없음 |
| 겹침 | 오너 P05와 같은 파일·함수(`business_today`). 실패 테스트·메커니즘은 다름. 분할 규칙: P06–P05 같은 split |

| id | INJ-P07 |
|---|---|
| 제목 | 풀 용량 계산에서 추가 연결 한도를 차감 |
| 주입 위치 | `backend/app/metrics.py:107`: `capacity.add_metric([], POOL_SIZE + POOL_MAX_OVERFLOW)` → `POOL_SIZE - POOL_MAX_OVERFLOW` |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", `tests/test_metrics.py::test_pool_gauges_follow_the_pool_at_scrape_time`, 서명 `AssertionError: assert 'academy_db_pool_capacity 10.0' in text`. ci_conclusion=failure |
| 실현 가능성 근거 | 5−5=0이라 `academy_db_pool_capacity 0.0`이 노출되고 169행 단언이 실패한다. capacity를 단언하는 테스트는 이것 하나다. `/metrics`는 스키마 밖(`include_in_schema=False`)이라 생성 문서 검사와 무관하다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS_WITH_NOTE, 재설계 요청 없음. **lab 확인 항목**: 대표 메시지. pytest 단언 재작성이 `text`를 값으로 펼쳐 서명 문자열 전체가 그대로 나오지 않을 수 있으므로 `assert 'academy_db_pool_capacity 10.0' in`까지를 기준으로 lab 로그와 대조 |

| id | INJ-P08 |
|---|---|
| 제목 | 양수 ID 변환 중 소수부를 버림 |
| 주입 위치 | `frontend/src/shared/workingContext.ts:12`: `const id = Number(value)` → `const id = Math.trunc(Number(value))` |
| run_mode | single |
| 예상 실패 | frontend / "Frontend unit tests (Vitest)", `src/shared/workingContext.test.ts > working context > adds the return path to a link and parses ids strictly`, `AssertionError: expected 1 to be undefined`. ci_conclusion=failure |
| 실현 가능성 근거 | `positiveId('1.5')`가 1을 반환해 30행이 실패한다. '7'·'0'·null 단언은 통과한다. 다른 화면 테스트는 소수 ID를 넣지 않는다. tsc·oxlint에 걸리지 않는다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS, 재설계 요청 없음 |

| id | INJ-T06 |
|---|---|
| 제목 | 검증 순서 테스트에서 초과 점수를 만점으로 입력 |
| 주입 위치 | `backend/tests/test_domain.py:60`: `correctCount=40,` → `correctCount=39,` |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", `tests/test_domain.py::test_validation_order_matches_java`, `Right contains one more item: ('correctCount', 'totalCount보다 클 수 없습니다.')`. ci_conclusion=failure |
| 실현 가능성 근거 | 39>39가 거짓이라 `domain.py`의 `correct > total` 오류가 추가되지 않아 실제 목록 5개, 기대 6개다. 변경 줄은 파일에서 유일하다. 제품은 정상이고 테스트 입력만 바뀐다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS, 재설계 요청 없음 |

| id | INJ-T07 |
|---|---|
| 제목 | 중복 변수를 그대로 반환한다고 잘못 기대 |
| 주입 위치 | `backend/tests/test_phase8_template_engine.py:22`: `== ["학생명", "출결"]` → `== ["학생명", "학생명", "출결"]` |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", `tests/test_phase8_template_engine.py::test_parse_accepts_whitelisted_variables_only`, `At index 1 diff: '출결' != '학생명'`. ci_conclusion=failure |
| 실현 가능성 근거 | 제품은 `dict.fromkeys`로 중복을 제거한다(`engine.py:75`). 기대값만 틀린다. 줄 폭 85로 E501 한도 100 이내. 같은 테스트의 이후 단언은 생략되나 다른 testcase에 영향이 없다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS, 재설계 요청 없음 |

| id | INJ-T08 |
|---|---|
| 제목 | 비활성화된 DB API에 인증 실패 상태를 기대 |
| 주입 위치 | `backend/tests/test_api.py:40`: `assert me.status_code == 404` → `== 401` (`test_database_apis_are_disabled_by_default`의 첫 me 조회 직후만) |
| run_mode | single |
| 예상 실패 | backend / "Backend unit tests (no DB)", `tests/test_api.py::test_database_apis_are_disabled_by_default`, `assert 404 == 401`. ci_conclusion=failure |
| 실현 가능성 근거 | `auth/router.py:31`의 `require_local_db_api` 의존성이 404 `DB_API_DISABLED`를 내고(`security.py:13-16`), conftest는 인증 의존성만 덮어써서 404가 유지된다. monkeypatch는 종료 시 복원된다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS, 재설계 요청 없음 |

| id | INJ-E04 |
|---|---|
| 제목 | 백엔드 서비스의 호스트 포트와 마이그레이션 접속 포트 불일치 |
| 주입 위치 | `.github/workflows/ci.yml:29` (`jobs.backend.services.postgres.ports`): `- 55432:5432` → `- 55433:5432`. **29행만** 바꾼다(같은 문자열이 e2e job 211행에도 있으나 건드리지 않는다) |
| run_mode | single |
| 예상 실패 | backend / "Run Alembic migrations on empty isolated PostgreSQL 17.6 (service container)", 서명 `connection to server at "127.0.0.1", port 55432 failed: Connection refused`. 이후 통합 단계 건너뜀. ci_conclusion=failure |
| 실현 가능성 근거 | 컨테이너 내부 `pg_isready`(health check)는 통과하지만 alembic 접속 URL(80행)은 호스트 55432를 가리켜 연결이 거부된다. 앞 단계(설치, ruff, 생성 문서, 단위 테스트)는 DB를 쓰지 않는다. ci.yml을 읽는 테스트는 없다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS_WITH_NOTE, 재설계 요청 없음. **lab 확인 항목**: (1) psycopg3 오류 문구(SQLAlchemy `OperationalError`로 감싸지며 서명은 부분 문자열), (2) 업로드 단계에서 `pytest-postgres.xml` 없이 `pytest-unit.xml`만 있을 때 추가 실패로 기록되는지(`if-no-files-found: error`는 파일이 하나도 없을 때만 적용될 것으로 추정) |
| 관찰 | 오너 최초 설계 E01과 파일·줄·변경값이 완전히 같았다(§7) |

| id | INJ-F03 |
|---|---|
| 제목 | 서버 기동 모의 응답에 4xx와 5xx를 무작위로 혼합 |
| 주입 위치 | `frontend/src/shared/api/serverWake.test.ts:23`: `httpError(404)` → `httpError(Math.random() < 0.5 ? 404 : 503)` |
| run_mode | repeat |
| repeat | 같은 커밋 전체 워크플로 총 10회(재실행 9회), 예상 실패 비율 0.5 |
| 예상 실패 | frontend / "Frontend unit tests (Vitest)", `src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server`, `AssertionError: expected false to be true`(503일 때만). ci_conclusion=failure(시도에 따라) |
| 실현 가능성 근거 | `serverWake.ts`의 `pingServer`는 응답 status가 500 미만일 때만 true다. fake timers는 `Math.random`을 대체하지 않고 Vitest 설정에 retry가 없다. 10회 중 양쪽 결과가 모두 나올 확률은 약 99.8%. 시드 없는 실제 비결정성이며 F01과 달리 attempt로 고정되지 않는다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS_WITH_NOTE, 재설계 요청 없음. **lab 확인 항목(T-205 실측으로 갱신, FU-007)**: (1) 재실행 방법: 성공한 시도 뒤에는 "Re-run failed jobs"를 쓸 수 없으므로 `gh run rerun <run-id>`(전체)로 총 10회를 채웠다(확인됨). 실패한 시도 뒤에는 `--failed`를 쓸 수 있다. (2) **관측 5/10**(통과 5 = attempt 1·2·6·7·9, 실패 5 = 3·4·5·8·10, 비율 0.5로 설계값과 같다). (3) 첫 시도가 통과하면 PR 체크는 초록이므로 실패한 attempt를 같은 run에 포함해 수집했다(확인됨). 전체 재실행 run은 최종 attempt가 실패라 분석기가 FLAKY(실패→통과)가 아니라 FAIL로 보고, 마지막 attempt의 JUnit만 남는다. 그래서 **비율 측정 run**(T-205 `51313333273`, 전체 재실행 10회, 최종 run.conclusion=failure)과 **증적 run**(FU-007 `51321031506`, 닫힌 PR #29를 다시 열어 받은 새 run, attempt 1·2·3 실패 → `--failed` 3회 → attempt 4 통과, 최종 run.conclusion=success, `junit-frontend-1~4` 보존)을 구분한다 |
| 겹침 | 오너 F01과 같은 "난수 기반" 계열(위치와 결정성은 다름). 분할 규칙: F03–F01 같은 split |

| id | INJ-N04 |
|---|---|
| 제목 | 통합 테스트 수집 대상에서 필수 모듈 한 개 누락 |
| 주입 위치 | `.github/workflows/ci.yml:90`: `python -m pytest -m postgres --junitxml=...` → `python -m pytest -m postgres --ignore=tests/test_postgres_integration.py --junitxml=...` |
| run_mode | single |
| 예상 실패 | backend / "Verify required PostgreSQL test modules actually ran", 서명 `No executed (non-skipped) PostgreSQL test in required module(s): tests/test_postgres_integration.py`. ci_conclusion=failure |
| 실현 가능성 근거 | 대상 모듈은 `pytestmark = pytest.mark.postgres`라 단위 단계에서도 제외돼 어디서도 실행되지 않고, 검증 스크립트가 `0 executed`와 `::error::`를 내며 exit 1 한다(`ci.yml:102-138`). 검토 보정: 설계자 risks의 "누락 모듈에 의존하는 DB 상태"는 해당 없음(이 모듈은 이름순으로 마지막이고 다른 모듈이 import하지 않음). 다른 필수 모듈 `test_auth_rbac_integration.py`는 정상 수집된다. verified_by=code_reading |
| feasibility_history | 1차 검토 PASS, 재설계 요청 없음 |
| 겹침 | 오너 N02와 같은 검출 단계·같은 메시지 접두(모듈·메커니즘은 다름). 분할 규칙: N04–N02 같은 split. N03과는 증적 형태가 다름(N03은 CI success) |

## 6. 결정 사항 (결정됨, 오너)
- **Q-1 NOT_RUN과 CI 결론 — 결정됨(2026-12-22, 오너)**: CI 결론이 success인 NOT_RUN(N01, N03)은 정상 평가 항목이며 기대 판정은 NOT_RUN이다. 실현 가능성 기준은 "CI가 그 분류로 실패한다"가 아니라 "의도한 분류가 증적에 드러난다"이다(NOT_RUN은 CI가 성공해도 된다). N03은 드러남의 근거가 기준 run과의 테스트 수 비교에 의존한다는 한계를 둔다.
- **Q-2 카탈로그 형식 — 결정됨(2026-12-22, 오너)**: §3의 필드 구성을 카탈로그 형식 v0.1로 확정한다.
- **Q-3 FLAKY 재현성 — 결정됨(2026-12-22, 오너)**: F01(attempt 기반 시드)은 그대로 둔다. 설계된 흔들림이며 실제 비결정성을 대표하지 않는 한계를 기록한다. 실제 경쟁 조건은 F02다.
- **결정 1(A) — 결정됨(2026-12-23, 오너)**: 오너 E01이 독립 E04와 완전히 같아 독립 E04는 그대로 두고 오너 E01을 다른 ENVIRONMENT 결함(이미지 태그)으로 재설계했다(§4-3).
- **결정 2 — 결정됨(2026-12-23, 오너)**: 부분 겹침 쌍 P06–P05, N04–N02, F03–F01은 같은 split에 둔다(§2). **확대(2026-12-26, 오너, DEC-042)**: 규칙 경로 클러스터의 test_key가 같은 주입도 같은 split에 둔다(E02–E04, P01–P02–T01 추가). 설계 내용은 바꾸지 않는다.

## 7. 한계·관찰
- **설계자 수렴(편향 점검 신호, DEC-016)**: 독립 설계자(요청서에 오너 설계를 알리지 않음)와 오너가 ENVIRONMENT에서 완전히 같은 결함(`ci.yml:29`, 55432→55433)에 수렴했다. 포트 매핑 불일치가 이 SUT의 CI에서 가장 눈에 띄는 환경 결함이라는 뜻일 수 있으며, 설계자와 무관하게 쉬운 결함이 평가에 몰릴 수 있다는 신호로 본다. 오너 E01은 독립 E04와 중복이라 재설계했다(2026-12-23). n이 작아 기술 통계로만 기록하고 유의성 주장은 하지 않는다.
- 일부 부분 겹침(P06–P05, N04–N02, F03–F01)은 분할 규칙(§2)으로 같은 split에 둔다.
- 실현 가능성은 27건 모두 코드 읽기 기반이다. 새 E01의 오류 문구와 증적 형태, P07·E04·F03의 lab 확인 항목은 T-203~205에서 실제 run으로 확인한다.
- 원문 사본에는 `-text` 지정이 없어 Windows 체크아웃에서 줄바꿈이 바뀔 수 있다. 해시 검증은 Git 객체(`git show <ref>:eval/injection_designs_independent.v1.md | sha256sum`)로 한다.
- F01은 설계된 흔들림이며 실제 비결정성을 대표하지 않는다. 실제 비결정성은 F02, F03이다(결정 Q-3).
- **관찰 1(T-204, T04 JUnit)**: Vitest JUnit이 처리되지 않은 오류(unhandled error)를 testcase로 센다. T04 주입 run은 실패 testcase 3건 외에 `rawData.some is not a function` 유사 testcase 3건이 더해져 `tests=126`(기준 123)이다. 분석기가 이런 유사 testcase를 처리할 수 있어야 한다(`eval/injection_runs.batch2.*`).
- **관찰 2(T-205, 전체 재실행의 JUnit)**: 전체 재실행(`gh run rerun <id>`, F02·F03)은 마지막 attempt의 JUnit artifact만 남기고, 앞선 attempt의 testcase 결과는 단계 로그에만 있다. `--failed` 재실행(F01, FU-007 증적 run)은 모든 attempt의 `junit-<job>-<n>`을 남긴다. 다만 통과한 job은 다시 실행하지 않으므로 그 job의 artifact는 attempt 1 것뿐이다.
- **관찰 3(FU-007, ci_conclusion)**: FLAKY 증적 run의 최종 `run.conclusion`은 마지막 attempt를 따라 success(증적 run)이거나 failure(측정 run)다. 실패 attempt는 attempt별 데이터에만 남으므로 `ci_conclusion` 라벨을 run.conclusion만으로 정의하면 증적 run이 CI 통과로 보인다(T-206 라벨 정의에서 결정).
- **관찰 4(FU-007, 증적 run의 비율)**: 증적 run은 첫 통과에서 멈추므로 그 재실행 결과를 비율에 합산하면 통과 쪽으로 치우친다. 비율의 기록은 측정 run이 맡고 증적 run은 형태 증거로만 쓴다.
- **관찰 5(FU-007, 설계 시점 추정의 한계)**: P03 v1은 호출처가 한 곳이고 그 경로를 검증하는 테스트가 없어 MISMATCH였고, P04는 테스트 이름만 보고 3건을 예상했으나 15건이 실패하고 예상 3건 중 1건은 통과했다. 이름 기반 추정은 틀릴 수 있어 호출 경로와 단언 줄을 직접 읽어야 한다(P03 v2는 그렇게 설계해 예상과 실측이 일치).

## 변경 이력
| 버전 | 일자 | 내용 |
|---|---|---|
| 0.1 | 2026-12-22 | OWNER 18건 초안, 독립 9건 자리, 실현 가능성은 코드 읽기 기반 |
| 0.2 | 2026-12-22 | 오너 결정 반영: Q-1(NOT_RUN success 허용, 실현 가능성 기준 변경), Q-2(형식 v0.1 확정), Q-3(F01 한계 기록) |
| 0.3 | 2026-12-23 | 독립 설계 9건 통합(§5, 원문 보존 `eval/injection_designs_independent.v1.md`), 1차 실현 가능성 검토 반영(PASS 6, PASS_WITH_NOTE 3), 오너 E01을 독립 E04와 완전 중복이라 재설계(이미지 태그), 분할 규칙(P06–P05, N04–N02, F03–F01 같은 split), 설계자 수렴 관찰 추가 |
| 0.4 | 2026-12-23 | FU-007(오너 승인): ① P03 교체: T-204에서 MISMATCH였던 `require_classroom_access` 조건 삭제(v1, 브랜치 `inj/INJ-P03` 보존)를 실제 테스트가 지나는 `classrooms_for_principal`의 직원 일치 조건 삭제(v2, `inj/INJ-P03-v2`)로 바꿔 재주입, 예상과 실측이 일치(MATCH, run 51320933198). ② P04 예상 실패를 실측 15건으로 정정(분류·주입 불변, 재주입 없음). ③ F02·F03에 비율 측정 run과 증적 run을 구분해 기록, F03 확인 항목을 T-205 실측(전체 재실행, 관측 5/10)으로 갱신. ④ §7에 관찰 1~5 추가. 독립 설계 항목(P06~P08, T06~T08, E04, F03, N04)의 설계 내용(대상 파일, 변경, 분류, 기대 실패)은 바꾸지 않았다(F03은 확인 항목·관측 기록만 갱신) |
