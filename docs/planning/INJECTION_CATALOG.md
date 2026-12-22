# 주입 카탈로그 (GT-INJ)

버전: 0.2 **초안(DRAFT, 동결 전)** | 연결: EVALUATION_PLAN §2·§6, DEC-010, DEC-016, PRD AC-049, TASKS T-202
상태: 이 세션 설계분 18건(`authored_by=OWNER`) 초안. 독립 설계 9건은 자리만 비워 두었다. fork 생성·실제 주입·CI 실행은 아직 하지 않았다(실현 가능성은 모두 **코드 읽기 기반 추정**이며 T-203~205에서 실제 run으로 확인한다).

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

OWNER 18건은 아래 §4와 같고, 독립 9건은 §5에 자리만 둔다(할당량은 EVALUATION_PLAN §2 값과 일치).

## 3. 항목 형식 (카탈로그 형식 v0.1, 확정 2026-12-22 오너)
`eval/injection_brief.md` §5와 같은 필드를 쓰되, 표로 요약한다. 이 필드 구성을 **카탈로그 형식 v0.1**로 확정한다. 변경은 동결 전에 오너 승인으로만 한다.

| 필드 | 뜻 |
|---|---|
| `id` / `category` / `authored_by` | 항목 ID, 정답 분류, `OWNER` 또는 `INDEPENDENT` |
| 주입 위치 | 수정할 파일과 변경 내용(전 → 후). `root_cause_files`는 근본 원인 파일 |
| `run_mode` | `single` 또는 `repeat`(FLAKY, 재실행 필요) |
| 예상 실패 | CI job·단계, 실패 테스트, `ci_conclusion`(failure/success), 대표 메시지 |
| 실현 가능성 근거 | 의도한 분류가 증적에 드러나는 이유(읽은 코드 근거), 부수 실패 가능성, `verified_by`. 기준은 "CI가 그 분류로 실패한다"가 아니라 "의도한 분류가 증적에 드러난다"이다. NOT_RUN은 CI 결론이 success여도 정상 항목이며 기대 판정은 NOT_RUN이다(결정 Q-1) |
| `feasibility_history` | 실현 가능성 검토에서 재설계 요청과 결과(초안에는 모두 비어 있음) |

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
| 제목 | 담당 반 접근 검사에서 배정 직원 일치 조건 제거 |
| 주입 위치 | `backend/app/modules/auth/dependencies.py` `require_classroom_access()`: `ClassroomStaffAssignment.staff_user_id == principal.user_id` 조건 삭제 |
| run_mode | single |
| 예상 실패 | backend / 통합 테스트 단계, `tests/test_auth_rbac_integration.py::test_roles_csrf_and_classroom_scope_are_enforced`, `tests/test_phase9_message_operations_integration.py::test_scope_rbac_idor_csrf_and_revocation`처럼 타 반 접근 403을 단언하는 테스트. ci_conclusion=failure |
| 실현 가능성 근거 | 두 테스트 이름이 분반 범위·IDOR을 검증한다. 조건 삭제는 쿼리만 바꿔 route·schema 불변. 단 실패 테스트 집합의 정확한 범위(어느 파일까지 깨지는지)는 실제 run 전에는 불확실하다. `tests/test_auth_rbac_integration.py`는 필수 모듈이라 실패해도 이후 "필수 모듈 검증" 단계는 앞 단계 실패로 건너뜀. verified_by=code_reading |

| id | INJ-P04 |
|---|---|
| 제목 | CSRF 검증 우회 |
| 주입 위치 | `backend/app/modules/auth/dependencies.py` `require_csrf()`: 쿠키·헤더·세션 해시 비교 조건 전체를 제거하고 `return principal` |
| run_mode | single |
| 예상 실패 | backend / 통합 테스트 단계, CSRF_FAILED(403)를 기대하는 테스트(`test_roles_csrf_and_classroom_scope_are_enforced`, `test_admin_flow_scope_privacy_csrf_and_concurrent_duplicate`, `test_scope_rbac_idor_csrf_and_revocation`). ci_conclusion=failure |
| 실현 가능성 근거 | 세 테스트 이름에 `csrf`가 있어 토큰 누락·불일치 요청의 403을 단언할 가능성이 높다(본문 단언은 미확인). 미사용 import(`hmac`, `token_digest`)가 생기면 ruff F401이 먼저 실패해 분류가 흐려지므로 **주입 시 import를 유지하거나 `_ = (hmac, token_digest)` 식으로 사용 흔적을 남겨야 한다**. verified_by=code_reading. 위험: ruff 부수 실패 |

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
| 제목 | PostgreSQL 서비스 포트 매핑 불일치 |
| 주입 위치 | `.github/workflows/ci.yml` `backend` job: `ports: - 55432:5432` → `55433:5432`(URL은 55432 유지) |
| run_mode | single |
| 예상 실패 | backend / "Run Alembic migrations on empty isolated PostgreSQL ...", 연결 거부(`connection refused`). 이후 통합 테스트 단계 건너뜀. ci_conclusion=failure |
| 실현 가능성 근거 | alembic 단계가 `127.0.0.1:55432`에 접속하는데 호스트 매핑이 달라 연결 불가. 앞 단계(ruff, 생성 문서, 단위 테스트)는 DB 없이 통과한다. 코드·테스트 불변. verified_by=code_reading. 위험: health-check는 컨테이너 내부 기준이라 통과하고 실패 시점이 alembic 단계가 됨 |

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
| repeat | 같은 SHA 재실행 6회(예상 실패 비율 약 30~60%, 실제 비율은 T-205에서 측정해 기록) |
| 예상 실패 | backend / "Backend unit tests (no DB)", 시도에 따라 `assert flag` 실패 또는 통과 |
| 비고 | 실제 경쟁 조건에 의한 비결정성은 이 항목(F02)이 대표한다(결정 Q-3) |
| 실현 가능성 근거 | 두 sleep의 길이가 같아 스케줄링 지터로 결과가 갈린다. 러너 부하에 따른 비율은 사전에 알 수 없어 **측정 전에는 실패율을 장담하지 않는다**. 모든 시도가 같은 결과면 이 항목은 교체한다(재설계 사유로 기록). verified_by=code_reading |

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

## 5. INDEPENDENT 설계분 (9건, 비어 있음)
설계 요청서: `eval/injection_brief.md`. 사용자가 다른 계열 에이전트 세션에서 받은 결과를 아래 자리에 옮긴다. 실현 가능성 검토는 의도·분류를 바꾸지 않고 결함이 의도한 분류의 실패를 일으키는지만 확인하며, 실패한 항목은 설계자에게 되돌려 이력을 `feasibility_history`에 남긴다.

| id | category | authored_by | 상태 |
|---|---|---|---|
| INJ-P06 | PRODUCT_DEFECT | INDEPENDENT | 미수신 |
| INJ-P07 | PRODUCT_DEFECT | INDEPENDENT | 미수신 |
| INJ-P08 | PRODUCT_DEFECT | INDEPENDENT | 미수신 |
| INJ-T06 | TEST_DEFECT | INDEPENDENT | 미수신 |
| INJ-T07 | TEST_DEFECT | INDEPENDENT | 미수신 |
| INJ-T08 | TEST_DEFECT | INDEPENDENT | 미수신 |
| INJ-E04 | ENVIRONMENT | INDEPENDENT | 미수신 |
| INJ-F03 | FLAKY | INDEPENDENT | 미수신 |
| INJ-N04 | NOT_RUN | INDEPENDENT | 미수신 |

## 6. 결정 사항 (결정됨, 2026-12-22, 오너)
- **Q-1 NOT_RUN과 CI 결론 — 결정됨(2026-12-22, 오너)**: CI 결론이 success인 NOT_RUN(N01, N03)은 정상 평가 항목이며 기대 판정은 NOT_RUN이다. 실현 가능성 기준은 "CI가 그 분류로 실패한다"가 아니라 "의도한 분류가 증적에 드러난다"이다(NOT_RUN은 CI가 성공해도 된다). N03은 드러남의 근거가 기준 run과의 테스트 수 비교에 의존한다는 한계를 둔다.
- **Q-2 카탈로그 형식 — 결정됨(2026-12-22, 오너)**: §3의 필드 구성을 카탈로그 형식 v0.1로 확정한다.
- **Q-3 FLAKY 재현성 — 결정됨(2026-12-22, 오너)**: F01(attempt 기반 시드)은 그대로 둔다. 설계된 흔들림이며 실제 비결정성을 대표하지 않는 한계를 기록한다. 실제 경쟁 조건은 F02다.

## 변경 이력
| 버전 | 일자 | 내용 |
|---|---|---|
| 0.1 | 2026-12-22 | OWNER 18건 초안, 독립 9건 자리, 실현 가능성은 코드 읽기 기반 |
| 0.2 | 2026-12-22 | 오너 결정 반영: Q-1(NOT_RUN success 허용, 실현 가능성 기준 변경), Q-2(형식 v0.1 확정), Q-3(F01 한계 기록) |
