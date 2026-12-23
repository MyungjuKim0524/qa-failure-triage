# 독립 결함 설계 9건

기준 커밋 `917063702718fba9f9b5342a3b4e7bc0f2750cc7`에서 각각 한 건만 적용한다고 가정한다. 변경 줄은 기존 들여쓰기를 유지한다. 서명은 예상 로그의 대표 부분이다.

## INJ-P06

```yaml
id: INJ-P06
category: PRODUCT_DEFECT
authored_by: INDEPENDENT
title: 시간대 없는 입력을 UTC로 간주
target_files:
  - backend/app/clock.py
root_cause_files:
  - backend/app/clock.py
change: |
  변경 전
    raise ValueError("business_today needs a timezone-aware datetime")
  변경 후
    moment = moment.replace(tzinfo=UTC)
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Backend unit tests (no DB)"
  failing_tests: ["tests/test_clock.py::test_a_naive_datetime_is_refused"]
  ci_conclusion: failure
  signature: "Failed: DID NOT RAISE <class 'ValueError'>"
non_goals_unaffected:
  - "기본 호출은 datetime.now(UTC)를 사용하며 시간대가 있는 경계값 테스트도 변경 분기를 지나지 않는다."
feasibility:
  basis: |
    코드 읽기 기반 추정. business_today의 moment.tzinfo is None 분기가 예외 대신 UTC를 붙인다. 테스트의 2026-12-17 12시 입력이 정상 날짜로 반환되어 pytest.raises가 실패한다.
  verified_by: code_reading
  risks: |
    시간대 없는 값을 명시적으로 넘기는 다른 호출자도 예외 대신 날짜를 받을 수 있다.
```

## INJ-P07

```yaml
id: INJ-P07
category: PRODUCT_DEFECT
authored_by: INDEPENDENT
title: 풀 용량 계산에서 추가 연결 한도를 차감
target_files:
  - backend/app/metrics.py
root_cause_files:
  - backend/app/metrics.py
change: |
  변경 전
    capacity.add_metric([], POOL_SIZE + POOL_MAX_OVERFLOW)
  변경 후
    capacity.add_metric([], POOL_SIZE - POOL_MAX_OVERFLOW)
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Backend unit tests (no DB)"
  failing_tests: ["tests/test_metrics.py::test_pool_gauges_follow_the_pool_at_scrape_time"]
  ci_conclusion: failure
  signature: "AssertionError: assert 'academy_db_pool_capacity 10.0' in text"
non_goals_unaffected:
  - "checked_out은 별도 게이지여서 3.0과 9.0 검사는 유지된다. 실제 엔진 설정과 API 스키마는 그대로다."
feasibility:
  basis: |
    코드 읽기 기반 추정. PoolCollector.collect에서 backend/app/db/session.py의 두 상수는 각각 5다. 합계 10 대신 0.0이 노출되어 두 번째 스크레이프의 마지막 단언이 실패한다.
  verified_by: code_reading
  risks: |
    전체 메트릭 본문을 비교하는 소비자가 있으면 차이가 보일 수 있다. pytest가 text 대신 본문을 펼쳐 표시할 수 있다.
```

## INJ-P08

```yaml
id: INJ-P08
category: PRODUCT_DEFECT
authored_by: INDEPENDENT
title: 양수 ID 변환 중 소수부를 버림
target_files:
  - frontend/src/shared/workingContext.ts
root_cause_files:
  - frontend/src/shared/workingContext.ts
change: |
  변경 전
    const id = Number(value)
  변경 후
    const id = Math.trunc(Number(value))
run_mode: single
repeat: null
expected_failure:
  job: frontend
  step: "Frontend unit tests (Vitest)"
  failing_tests: ["src/shared/workingContext.test.ts > working context > adds the return path to a link and parses ids strictly"]
  ci_conclusion: failure
  signature: "AssertionError: expected 1 to be undefined"
non_goals_unaffected:
  - "7은 그대로이며 0과 null은 거부된다. withReturn의 URL 조립과 정상 정수 분반 선택에는 영향이 없다."
feasibility:
  basis: |
    코드 읽기 기반 추정. positiveId가 정수 검사 전에 1.5를 1로 변환한다. Number.isInteger와 양수 조건이 모두 참이므로 toBeUndefined()가 실패한다.
  verified_by: code_reading
  risks: |
    소수 문자열을 쿼리나 세션에 넣는 다른 화면 테스트도 영향을 받을 수 있다.
```

## INJ-T06

```yaml
id: INJ-T06
category: TEST_DEFECT
authored_by: INDEPENDENT
title: 검증 순서 테스트에서 초과 점수를 만점으로 입력
target_files:
  - backend/tests/test_domain.py
root_cause_files:
  - backend/tests/test_domain.py
change: |
  변경 전
    correctCount=40,
  변경 후
    correctCount=39,
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Backend unit tests (no DB)"
  failing_tests: ["tests/test_domain.py::test_validation_order_matches_java"]
  ci_conclusion: failure
  signature: "Right contains one more item: ('correctCount', 'totalCount보다 클 수 없습니다.')"
non_goals_unaffected:
  - "해당 함수의 요청 객체만 바뀐다. 기본 메시지와 선택 항목 테스트는 별도 객체를 만든다."
feasibility:
  basis: |
    코드 읽기 기반 추정. totalCount=39를 유지한다. backend/app/domain.py의 validate_preview는 correct > total일 때만 해당 오류를 추가하므로 실제 목록은 5개이고 기대 목록은 6개다.
  verified_by: code_reading
  risks: |
    pytest의 목록 차이 출력이 축약되면 마지막 항목의 문구가 생략될 수 있다.
```

## INJ-T07

```yaml
id: INJ-T07
category: TEST_DEFECT
authored_by: INDEPENDENT
title: 중복 변수를 그대로 반환한다고 잘못 기대
target_files:
  - backend/tests/test_phase8_template_engine.py
root_cause_files:
  - backend/tests/test_phase8_template_engine.py
change: |
  변경 전
    assert parse_template("{학생명} {학생명} {출결}") == ["학생명", "출결"]
  변경 후
    assert parse_template("{학생명} {학생명} {출결}") == ["학생명", "학생명", "출결"]
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Backend unit tests (no DB)"
  failing_tests: ["tests/test_phase8_template_engine.py::test_parse_accepts_whitelisted_variables_only"]
  ci_conclusion: failure
  signature: "At index 1 diff: '출결' != '학생명'"
non_goals_unaffected:
  - "반환값 비교만 바뀌므로 렌더링 테스트의 공용 CTX나 제품 로직은 유지된다."
feasibility:
  basis: |
    코드 읽기 기반 추정. backend/app/modules/notifications/engine.py의 parse_template은 list(dict.fromkeys(names))로 최초 등장 순서만 보존한다. 같은 변수를 두 번 쓴 입력에 대해 중복된 기대 목록을 작성한 테스트가 실패한다.
  verified_by: code_reading
  risks: |
    첫 단언이 실패하면 같은 함수 아래의 잘못된 변수 반복 검사는 생략된다.
```

## INJ-T08

```yaml
id: INJ-T08
category: TEST_DEFECT
authored_by: INDEPENDENT
title: 비활성화된 DB API에 인증 실패 상태를 기대
target_files:
  - backend/tests/test_api.py
root_cause_files:
  - backend/tests/test_api.py
change: |
  test_database_apis_are_disabled_by_default의 첫 me 조회 직후만 변경 전
    assert me.status_code == 404
  변경 후
    assert me.status_code == 401
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Backend unit tests (no DB)"
  failing_tests: ["tests/test_api.py::test_database_apis_are_disabled_by_default"]
  ci_conclusion: failure
  signature: "assert 404 == 401"
non_goals_unaffected:
  - "함수 내부 단언만 바뀌며 monkeypatch는 실패 후에도 복원된다. 다른 요청과 제품 라우팅은 그대로다."
feasibility:
  basis: |
    코드 읽기 기반 추정. 이 테스트의 첫 me 조회 직후만 교체한다. monkeypatch로 DB API를 끄고 DB 모드를 제거한 뒤 /api/auth/me를 호출한다. 이어지는 DB_API_DISABLED 본문 기대와 달리 인증 단계의 401을 잘못 요구한다. backend/app/security.py는 비활성화 시 CompatibilityError(404, "DB_API_DISABLED", …)를 발생시킨다.
  verified_by: code_reading
  risks: |
    첫 단언에서 중단되어 같은 함수의 후속 응답 검사는 실행되지 않는다.
```

## INJ-E04

```yaml
id: INJ-E04
category: ENVIRONMENT
authored_by: INDEPENDENT
title: 백엔드 서비스의 호스트 포트와 마이그레이션 접속 포트 불일치
target_files:
  - .github/workflows/ci.yml
root_cause_files:
  - .github/workflows/ci.yml
change: |
  jobs.backend.services.postgres.ports에서만 변경 전
    - 55432:5432
  변경 후
    - 55433:5432
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Run Alembic migrations on empty isolated PostgreSQL 17.6 (service container)"
  failing_tests: []
  ci_conclusion: failure
  signature: "connection to server at \"127.0.0.1\", port 55432 failed: Connection refused"
non_goals_unaffected:
  - "설치, Ruff, 문서 검사와 DB 없는 단위 테스트는 서비스 연결이 필요 없다. e2e는 별도 러너의 기존 매핑을 쓴다."
feasibility:
  basis: |
    코드 읽기 기반 추정. jobs.backend.services.postgres.ports의 첫 매핑만 교체한다. 컨테이너 내부 pg_isready는 그대로 통과하지만 alembic upgrade head가 사용하는 ACADEMY_DATABASE_URL은 호스트 55432를 가리킨다. 연결 단계에서 중단된다.
  verified_by: code_reading
  risks: |
    55433이 점유되면 서비스 생성부터 실패할 수 있다. 55432에 다른 서비스가 있으면 오류가 달라진다. 이후 통합 테스트는 선행 실패로 생략된다.
```

## INJ-F03

```yaml
id: INJ-F03
category: FLAKY
authored_by: INDEPENDENT
title: 서버 기동 모의 응답에 4xx와 5xx를 무작위로 혼합
target_files:
  - frontend/src/shared/api/serverWake.test.ts
root_cause_files:
  - frontend/src/shared/api/serverWake.test.ts
change: |
  변경 전
    vi.mocked(apiClient.get).mockRejectedValueOnce(httpError(404))
  변경 후
    vi.mocked(apiClient.get).mockRejectedValueOnce(httpError(Math.random() < 0.5 ? 404 : 503))
run_mode: repeat
repeat: {reruns: 9, total_attempts: 10, expected_failure_rate: 0.5}
expected_failure:
  job: frontend
  step: "Frontend unit tests (Vitest)"
  failing_tests: ["src/shared/api/serverWake.test.ts > serverWake > treats any answer below 500 as a running server"]
  ci_conclusion: failure
  signature: "AssertionError: expected false to be true"
non_goals_unaffected:
  - "일회성 모의 응답은 단언 전에 소비된다. 다음 503 및 네트워크 오류 설정은 실패 시 등록되지 않는다. 제품과 E2E에는 변경이 없다."
feasibility:
  basis: |
    코드 읽기 기반 추정. 같은 폴더 serverWake.ts의 pingServer는 Axios 오류의 응답 상태가 500 미만이면 true를 반환한다. 두 번째 호출의 기대는 true로 고정되어 503일 때만 실패한다. 동일 커밋으로 전체 워크플로를 총 10회 실행하면 독립 균등 추출 가정에서 양쪽 결과를 모두 볼 확률은 약 99.8%다.
  verified_by: code_reading
  risks: |
    난수 고정이나 재시도 설정에 따라 관측 비율이 달라질 수 있다. 실패한 job만 재실행하면 성공 뒤 표본 수가 부족해질 수 있다.
```

## INJ-N04

```yaml
id: INJ-N04
category: NOT_RUN
authored_by: INDEPENDENT
title: 통합 테스트 수집 대상에서 필수 모듈 한 개 누락
target_files:
  - .github/workflows/ci.yml
root_cause_files:
  - .github/workflows/ci.yml
change: |
  변경 전
    run: python -m pytest -m postgres --junitxml=reports/pytest-postgres.xml
  변경 후
    run: python -m pytest -m postgres --ignore=tests/test_postgres_integration.py --junitxml=reports/pytest-postgres.xml
run_mode: single
repeat: null
expected_failure:
  job: backend
  step: "Verify required PostgreSQL test modules actually ran"
  failing_tests: []
  ci_conclusion: failure
  signature: "No executed (non-skipped) PostgreSQL test in required module(s): tests/test_postgres_integration.py"
non_goals_unaffected:
  - "tests/test_auth_rbac_integration.py도 postgres 마커를 사용하므로 수집 자체는 계속된다. 필수 모듈 목록과 JUnit 업로드는 유지한다."
feasibility:
  basis: |
    코드 읽기 기반 추정. Backend PostgreSQL 17.6 integration tests 단계의 명령만 교체한다. 대상 모듈은 pytestmark = pytest.mark.postgres라 단위 단계에서도 제외된다. test_student_crud_and_transaction_rollback 등은 reports/pytest-postgres.xml에 없고 후속 검증의 REQUIRED_MODULES 집계에 tests/test_postgres_integration.py: 0 executed가 출력되어 종료 코드 1이 된다.
  verified_by: code_reading
  risks: |
    나머지 통합 테스트가 독립적으로 통과해야 검증 단계까지 도달한다. 누락된 모듈에 의존하는 DB 상태가 있다면 앞 단계가 먼저 실패할 수 있다.
```