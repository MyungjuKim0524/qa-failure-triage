# 주입 배치 1 실행 기록 (T-203)

lab: `MyungjuKim0524/AcademyMessageManager-lab`, 기준 `main`=`7b9beaa`. 각 항목은 `inj/<case_id>` 브랜치 1커밋, PR(병합 없이 닫음), CI run attempt 1. 수집 경로는 `data/raw/` 기준(Git 제외). 원본 데이터: `eval/injection_runs.batch1.json`.

| case_id | 브랜치 / 커밋 | PR | run id | ci_conclusion | 실패 step | 판정 |
|---|---|---|---|---|---|---|
| INJ-N01 | inj/INJ-N01 / cd1655e | #3 | 51296969929 | success | (없음) E2E job skipped | MATCH |
| INJ-N02 | inj/INJ-N02 / 7ede37a | #4 | 51296977461 | failure | Verify required PostgreSQL test modules actually ran | MATCH |
| INJ-N03 | inj/INJ-N03 / c6fc05e | #5 | 51296983527 | success | (없음) | MATCH |
| INJ-N04 | inj/INJ-N04 / 20cefe9 | #6 | 51296991895 | failure | Verify required PostgreSQL test modules actually ran | MATCH |
| INJ-E01 | inj/INJ-E01 / a1db219 | #7 | 51296999326 | failure | Initialize containers | MATCH |
| INJ-E02 | inj/INJ-E02 / 371692b | #8 | 51297006556 | failure | Run Alembic migrations ... | MATCH |
| INJ-E03 | inj/INJ-E03 / ed5870b | #9 | 51297015402 | failure | Install backend dependencies (Backend·E2E 둘 다) | MATCH |
| INJ-E04 | inj/INJ-E04 / 8c219d2 | #10 | 51297022992 | failure | Run Alembic migrations ... | MATCH |

## NOT_RUN 증적
- N01: E2E job 결론 skipped, E2E 로그·`junit-e2e` 아티팩트 없음. run은 success.
- N03: run success. `pytest-postgres.xml` testcase 128건(N01 run 141건), `test_phase10_analytics_integration` testcase 0건(기준 run엔 있음). 기준 run 비교가 있어야 드러남(카탈로그 한계 그대로). 같은 base에서 N01 run의 postgres 파일을 기준으로 삼았으나 N01 변경은 e2e만이라 backend는 base와 동일하다.
- N02: skipped=5(기준 0), 필수 모듈 검증 단계 실패. N04: postgres testcase 135건(기준 141, 6건 감소), 같은 단계 실패.

## E01 확인
- 실패 위치: Backend job의 "Initialize containers"(사용자 단계 시작 전). 오류: `Error response from daemon: failed to resolve reference "docker.io/library/postgres:17.99-alpine": ... not found`(pull 3회 재시도 후 `##[error]Docker pull failed with exit code 1`). Backend junit 아티팩트 없음. E2E(205행 이미지)·Frontend는 success. 카탈로그 예상(이미지 pull 실패)과 일치.

## E04 PASS_WITH_NOTE 확인
1. psycopg 오류 문구: `psycopg.OperationalError: connection failed: connection to server at "127.0.0.1", port 55432 failed: Connection refused`, SQLAlchemy `OperationalError`로 감싸짐. 서명 부분 문자열과 일치.
2. 아티팩트 업로드 단계: success. `junit-backend-1`에 `pytest-unit.xml`만 있고(228 tests) `pytest-postgres.xml` 없음. 업로드에서 추가 실패 없음(추정이 맞았다).
- 후속 단계(통합 테스트·필수 모듈 검증)는 skipped.

## 참고
- E03 오류는 `conflicting dependencies`/`ResolutionImpossible`이 주이고 `no matching distributions`는 보조 문구. Backend·E2E 두 job이 같은 단계에서 실패.
- PR 닫기·브랜치 보존 완료, lab main 변경 없음.
