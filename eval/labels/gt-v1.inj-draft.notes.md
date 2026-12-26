# GT-INJ 라벨 초안 메모 (T-206 준비, 초안 — 오너 확인 전)

연결: `eval/labels/gt-v1.inj-draft.jsonl`(27행), `docs/planning/INJECTION_CATALOG.md` v0.4, `eval/injection_runs.*.json`, EVALUATION_PLAN §2

**갱신(2026-12-26, DEC-042)**: 초안 27행은 `gt-v1.jsonl`로 합쳐졌고 초안 파일은 지웠다. 바뀐 값은 INJ-N01 test_key `check::playwright`, INJ-N03 test_key `check::pytest-postgres`(expected_verdict BLOCKED 확정)뿐이다. 아래 §2 표의 split 열은 확대 전 초안 split이다. 현재 split은 `splits-v1.json`과 `splits-v1.method.md`다. 이 메모의 나머지(값의 출처, 불일치 표)는 준비 당시 기록으로 남긴다.

이 파일은 라벨 파일이 아니다. 초안 행의 값이 어디서 왔는지와, 카탈로그·run 기록이 서로 다른 곳을 기록한다. 카탈로그 설계 의도는 바꾸지 않았다.

## 1. 값의 출처
| 필드 | 출처 |
|---|---|
| `case_id` | 카탈로그 `id` (INJ-P01 …) |
| `category`, `authored_by` | 카탈로그 항목의 분류·`authored_by` (설계 분류) |
| `root_cause_files` | 카탈로그 "주입 위치"의 파일. SUT 저장소 기준 상대 경로. N03은 이름 변경 전·후 두 경로. 각 lab 커밋의 변경 파일 목록(`gh api .../commits/<sha>`, GET)과 파일 단위로 일치함을 확인했다 |
| `run_ref` | `lab/<run id>@attempt<n>`(single) 또는 `lab/<run id>@attempts1-<N>`(repeat). 수집 원본은 `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/<run id>`. **형식은 이 초안의 제안이다**(`parse_labels`는 비어 있지 않은 문자열이면 받는다). T-207b가 쓰는 형식이 있으면 맞춘다 |
| `evidence_links` | lab PR URL, lab 커밋 URL (run 기록의 `pr_number`, `commit_sha`) |
| `test_key` | 수집 run을 규칙 경로(`_load_run` → `evidence_from_index` → `judge` → `classify`, LLM·pack·리포트 없음)로 읽은 클러스터의 `test_key`. 클러스터가 여럿이면 카탈로그가 가장 먼저 적은 실패 테스트(P01~P05), 그 외에는 규칙 경로 순서의 첫 클러스터(JUnit 'unhandled errors' 유사 testcase 제외). 나머지 클러스터는 아래 표의 "클러스터 수"로 알 수 있다 |
| `expected_verdict` | **이 초안의 제안(미정)**. `Verdict`에 NOT_RUN이 없어 카탈로그의 "기대 판정 NOT_RUN"을 그대로 옮길 수 없다. 규칙: 테스트가 실패하는 설계(PRODUCT·TEST)=FAIL, 필수 단계가 실패하거나 실행되지 않는 설계(ENVIRONMENT·NOT_RUN)=BLOCKED, 시도에 따라 결과가 갈리는 설계(FLAKY)=UNSTABLE. 분석기 출력에서 가져오지 않았다. 아래 "규칙 경로 판정" 열은 대조용이다 |
| `labeled_by`, `labeled_at` | 초안 표시(`DRAFT-UNCONFIRMED:…`), 초안 작성 시각. 오너가 확인할 때 바꾼다 |

## 2. 행별 표 (split은 `splits-v1.draft.json`)
| id | split | 분류 | authored_by | lab PR | run | 규칙 경로 판정 | expected_verdict(초안) | 클러스터 수 | test_key |
|---|---|---|---|---|---|---|---|---|---|
| INJ-P01 | test | PRODUCT_DEFECT | OWNER | #11 | 51308571815@attempt1 | FAIL | FAIL | 2 | `tests.test_phase10_analytics_integration::test_class_attendance_counts_match_hand_calculation` |
| INJ-P02 | dev | PRODUCT_DEFECT | OWNER | #12 | 51308643686@attempt1 | FAIL | FAIL | 3 | `tests.test_phase10_analytics_integration::test_empty_period_returns_zero_counts_and_no_rates` |
| INJ-P03 | test | PRODUCT_DEFECT | OWNER | #30 | 51320933198@attempt1 | FAIL | FAIL | 2 | `tests.test_phase9_message_operations_integration::test_scope_rbac_idor_csrf_and_revocation` |
| INJ-P04 | test | PRODUCT_DEFECT | OWNER | #14 | 51308706037@attempt1 | FAIL | FAIL | 15 | `tests.test_auth_rbac_integration::test_roles_csrf_and_classroom_scope_are_enforced` |
| INJ-P05 | test | PRODUCT_DEFECT | OWNER | #15 | 51308720776@attempt1 | FAIL | FAIL | 4 | `tests.test_clock::test_the_business_day_changes_at_15_utc` |
| INJ-P06 | test | PRODUCT_DEFECT | INDEPENDENT | #16 | 51308738304@attempt1 | FAIL | FAIL | 1 | `tests.test_clock::test_a_naive_datetime_is_refused` |
| INJ-P07 | dev | PRODUCT_DEFECT | INDEPENDENT | #17 | 51308755836@attempt1 | FAIL | FAIL | 1 | `tests.test_metrics::test_pool_gauges_follow_the_pool_at_scrape_time` |
| INJ-P08 | dev | PRODUCT_DEFECT | INDEPENDENT | #18 | 51308777069@attempt1 | FAIL | FAIL | 1 | `src/shared/workingContext.test.ts::working context > adds the return path to a link and parses ids strictly` |
| INJ-T01 | test | TEST_DEFECT | OWNER | #19 | 51308798336@attempt1 | FAIL | FAIL | 1 | `tests.test_phase10_analytics_integration::test_class_attendance_counts_match_hand_calculation` |
| INJ-T02 | dev | TEST_DEFECT | OWNER | #20 | 51308818500@attempt1 | FAIL | FAIL | 1 | `workflows.spec.ts::Task 14-A2: 핵심 교육 업무 E2E (R20, R14) › 엑셀 미리보기·확정 후 생성된 메시지 초안을 확정하고 모의 발송한다` |
| INJ-T03 | test | TEST_DEFECT | OWNER | #21 | 51308838870@attempt1 | FAIL | FAIL | 1 | `tests.test_clock::test_the_default_is_now_in_korea` |
| INJ-T04 | dev | TEST_DEFECT | OWNER | #22 | 51308859568@attempt1 | FAIL | FAIL | 4 | `src/features/analytics/AnalyticsPage.test.tsx::AnalyticsPage > shows the attendance figures from the server, the distribution in words and the excluded lessons` |
| INJ-T05 | test | TEST_DEFECT | OWNER | #23 | 51312211951@attempt1 | FAIL | FAIL | 1 | `tests.test_phase81_workbook_parser::test_blocks_students_scores_and_validation` |
| INJ-T06 | test | TEST_DEFECT | INDEPENDENT | #24 | 51308892917@attempt1 | FAIL | FAIL | 1 | `tests.test_domain::test_validation_order_matches_java` |
| INJ-T07 | test | TEST_DEFECT | INDEPENDENT | #25 | 51308911668@attempt1 | FAIL | FAIL | 1 | `tests.test_phase8_template_engine::test_parse_accepts_whitelisted_variables_only` |
| INJ-T08 | dev | TEST_DEFECT | INDEPENDENT | #26 | 51308928953@attempt1 | FAIL | FAIL | 1 | `tests.test_api::test_database_apis_are_disabled_by_default` |
| INJ-E01 | dev | ENVIRONMENT | OWNER | #7 | 51296999326@attempt1 | BLOCKED | BLOCKED | 1 | `step::Backend::Initialize containers` |
| INJ-E02 | test | ENVIRONMENT | OWNER | #8 | 51297006556@attempt1 | BLOCKED | BLOCKED | 1 | `step::Backend::Run Alembic migrations on empty isolated PostgreSQL 17.6 (service container)` |
| INJ-E03 | test | ENVIRONMENT | OWNER | #9 | 51297015402@attempt1 | BLOCKED | BLOCKED | 2 | `step::Backend::Install backend dependencies (pinned by ci-constraints.txt)` |
| INJ-E04 | test | ENVIRONMENT | INDEPENDENT | #10 | 51297022992@attempt1 | BLOCKED | BLOCKED | 1 | `step::Backend::Run Alembic migrations on empty isolated PostgreSQL 17.6 (service container)` |
| INJ-F01 | test | FLAKY | OWNER | #27 | 51313298016@attempts1-2 | UNSTABLE | UNSTABLE | 1 | `tests.test_probe_seed::test_probe_seed_by_run_attempt` |
| INJ-F02 | dev | FLAKY | OWNER | #28 | 51321541592@attempts1-2 | UNSTABLE | UNSTABLE | 1 | `tests.test_probe_race::test_probe_thread_race` |
| INJ-F03 | test | FLAKY | INDEPENDENT | #29 | 51321031506@attempts1-4 | UNSTABLE | UNSTABLE | 1 | `src/shared/api/serverWake.test.ts::serverWake > treats any answer below 500 as a running server` |
| INJ-N01 | test | NOT_RUN | OWNER | #3 | 51296969929@attempt1 | BLOCKED | BLOCKED | 0 | `(비움)` |
| INJ-N02 | test | NOT_RUN | OWNER | #4 | 51296977461@attempt1 | BLOCKED | BLOCKED | 1 | `step::Backend::Verify required PostgreSQL test modules actually ran` |
| INJ-N03 | dev | NOT_RUN | OWNER | #5 | 51296983527@attempt1 | PASS | BLOCKED ⚠ | 0 | `(비움)` |
| INJ-N04 | test | NOT_RUN | INDEPENDENT | #6 | 51296991895@attempt1 | BLOCKED | BLOCKED | 1 | `step::Backend::Verify required PostgreSQL test modules actually ran` |

⚠ = 초안의 expected_verdict와 규칙 경로 판정이 다름: INJ-N03 하나. 카탈로그는 N03을 "CI success, 기대 판정 NOT_RUN"으로 정하고 "기준 run과의 테스트 수 비교가 필요"하다는 한계를 적었다. 규칙 경로는 필수 모듈이 아닌 파일이 사라진 것을 PASS로 읽는다(`eval/injection_runs.batch1.json` N03: 13 fewer postgres testcases). 초안은 카탈로그를 따라 BLOCKED(= PASS가 아님)로 적었다. False PASS 지표(정답 기대 판정이 PASS가 아닌 케이스를 PASS로 보고한 수)에 직접 들어가므로 오너가 확인해야 한다.

## 3. 비운 칸
| case_id | 칸 | 이유 |
|---|---|---|
| INJ-N01 | `test_key` | run 51296969929는 e2e job이 skipped이고 실패한 테스트·단계가 없다. 규칙 경로는 판정 BLOCKED만 내고 클러스터를 만들지 않아 test_key를 얻지 못했다 |
| INJ-N03 | `test_key` | run 51296983527은 CI success이고 규칙 경로 판정은 PASS, 클러스터 0개다. 사라진 테스트가 증적에 직접 남지 않는다 |

`parse_labels`는 `test_key`를 `min_length=1`로 요구하므로 이 두 행 때문에 초안 파일 전체가 거부된다. 비운 채로 둔 것은 지시이며, 오너가 값(예: 단계 키나 사라진 테스트)을 정하면 풀린다. 이 PR에서 값을 지어 넣지 않았다.

## 4. 카탈로그와 run 기록(또는 lab 저장소)의 불일치·차이
값을 고치지 않고 표로만 적는다. "라벨에 쓴 값"은 초안 행이 따른 쪽이다.

| # | 항목 | 카탈로그 | run 기록·lab 저장소 | 라벨에 쓴 값 / 영향 |
|---|---|---|---|---|
| 1 | 기준 커밋 | §1 설계 기준 커밋 `9170637`(main, 2026-12-22). 단 P03 본문은 "기준 `7b9beaa`" | 모든 run 기록 `base_sha=7b9beaa`. lab `7b9beaa`는 `9170637`의 자식이고 `.github/dependabot.yml`만 지운 1커밋(`gh api compare`) | 값 변경 없음. 두 SHA의 코드 차이는 dependabot 설정뿐이라 주입 파일에는 영향이 없다. 카탈로그 §1에 `7b9beaa`가 적혀 있지 않은 점만 기록 |
| 2 | INJ-P03 | v0.4: v2(`inj/INJ-P03-v2`, PR #30, run 51320933198, `learningops/repository.py`) | `injection_runs.batch2.json`에는 v1(`inj/INJ-P03`, PR #13, run 51308686737, `auth/dependencies.py`, MISMATCH)이 그대로 있고 v2는 `injection_runs.followup.json`에만 있다 | v2 사용. 두 파일을 같이 읽으면 P03이 두 건으로 보이므로 주의 |
| 3 | INJ-P05 실패 테스트 | 3건(`test_the_business_day_changes_at_15_utc`, `test_any_timezone_gives_the_same_korean_day`, `test_app_code_does_not_use_the_servers_local_date`) | 4건: 위 3건 + `test_a_naive_datetime_is_refused`(주입이 본문 전체를 교체해 ValueError도 사라짐) | 카탈로그 첫 테스트를 test_key로 사용. 추가 1건은 **P06의 실패 테스트와 같다**(같은 split 규칙의 근거, `splits-v1.draft.method.md` 참조) |
| 4 | INJ-T04 run 기록 | — | `injection_runs.batch2.json`의 T04 항목에 `infra_hang_run` 필드(run 51308873466, 커밋 `aee3d3a`)가 붙어 있다. 그 run과 커밋은 T05의 것이고 T05 항목 본문이 같은 내용을 설명한다 | T04는 run 51308859568 사용. 필드가 잘못 붙은 것으로 보이나 기록은 고치지 않았다 |
| 5 | INJ-F02·F03 run | §4-4: 비율 측정 run(F02 51313314319, F03 51313333273)과 증적 run(F02 51321541592, F03 51321031506)을 구분. 증적 run은 "형태 증거" | `injection_runs.batch3.json`에는 측정 run만, 증적 run은 `followup.json`에만 있다. 규칙 경로 판정: 측정 run은 둘 다 FAIL(마지막 attempt 실패), 증적 run은 둘 다 UNSTABLE | 증적 run을 `run_ref`로 사용(UNSTABLE이 FLAKY 설계와 맞음). 측정 run으로 하려면 `run_ref`만 바꾸면 된다. F02·F03의 최종 `run.conclusion`은 success라 `ci_conclusion`을 run.conclusion만으로 정의하면 CI 통과로 보인다(카탈로그 관찰 3, T-206 라벨 정의에서 결정) |
| 6 | INJ-P04 실패 목록 | v0.4가 실측 15건으로 갱신됨(설계 시점 3건 중 `test_scope_rbac_idor_csrf_and_revocation`은 통과) | 15개 클러스터가 카탈로그 목록과 이름까지 같다 | 불일치 없음(이미 문서화). test_key는 카탈로그 목록 첫 항목 `test_roles_csrf_and_classroom_scope_are_enforced` |
| 7 | 클러스터 중복(분할 규칙 밖) | §2 분할 규칙은 쌍 3개(P06–P05, N04–N02, F03–F01)만 | 규칙 경로 클러스터의 `test_key`가 같은 다른 쌍: INJ-E02–E04(같은 단계 `Run Alembic migrations …`), INJ-P01–T01(같은 테스트), INJ-P01–P02(`test_student_attendance_rows_cover_period_rules`). 카탈로그 쌍인 N02–N04(같은 단계), P05–P06(같은 테스트)는 일치 | 규칙을 늘리지 않았다. 초안 split에서 P01–P02는 test/dev로 갈렸다(`splits-v1.draft.method.md` 참조) |
| 8 | INJ-N01·N03 기대 판정 | "기대 판정 NOT_RUN" | `Verdict`에 NOT_RUN 값이 없다. 규칙 경로 판정은 N01 BLOCKED(클러스터 0), N03 PASS(클러스터 0) | 위 §1·§2 참조. 두 행의 `test_key`는 비움 |

라벨에 영향 없는 확인: 카탈로그의 "주입 위치" 파일 = lab 커밋 변경 파일(27행 모두). 줄 단위 비교는 하지 않았다. 카탈로그 "예상 실패"와 실측의 차이는 각 항목 본문과 run 기록(`catalog_expected_match`)이 이미 기록한 것(P03 v1, P04, P05, T04 등) 외에 새로 찾은 것이 없다.

