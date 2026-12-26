# 교차 에이전트 블라인드 라벨 검토 묶음 (T-206, 초안)

연결: EVALUATION_PLAN §5-1·§6("검토자와 분석기가 같은 모델 계열이라 생기는 공유 편향"), DEC-040(2), TASKS T-206

**상태: 보낼 준비 완료(2026-12-26, DEC-042).** 라벨 값은 `gt-v1.jsonl`(33행)과 같다. GT-REAL 6행은 오너가 확정한 값이고, GT-INJ 27행은 주입 설계를 옮긴 값이다(N01·N03 test_key와 N03 expected_verdict는 DEC-042). 이 파일에는 분석기 출력, 프롬프트, Evidence Pack, 규칙 경로 판정, 카탈로그의 예상 실패를 넣지 않았다.

## 오너가 보내기 전에 할 일
1. 아래 "붙여넣기용 지시문" 전체를 다른 계열 에이전트(Codex 또는 Antigravity) 새 세션에 붙여 넣는다. 검토자는 한 명 이상, 서로 대화하지 않는 별도 세션이다.
2. 증적을 검토자에게 준다. 증적은 읽기 전용 사본 폴더로 준다: REAL은 `evidence-archive/runs/<run id>/`, INJ는 `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/<run id>/`. 두 폴더 모두 Git 제외다. 위 사본 밖(분석 결과, 리포트, 평가 출력)은 같이 주지 않는다.
3. **증적을 다른 서비스의 에이전트에 주는 것은 외부 전송이다**(AGENTS 상시 보안). 오너가 승인했다(DEC-042 4). 조건: 보내기 전에 Main이 보낼 사본 폴더 전체를 비밀·개인정보 스캔해 0건을 확인한다. 분석기 출력·프롬프트·Evidence Pack·카탈로그·run 기록 파일은 사본에 넣지 않는다.
4. GT-REAL 6행의 라벨은 아래 표에 옮겨 두었다(`gt-v1.jsonl`과 같은 값). 근거 링크는 검토자가 열어 볼 수 있도록 두 저장소 모두 공개 저장소다(확인함).
5. 검토자의 답을 받아 불일치 목록을 만들고, 불일치마다 오너가 판단해 `gt-v1.jsonl`을 고치거나 유지한다(기록을 남긴다). 해소한 뒤 `eval freeze`로 동결한다. 동결은 이 묶음의 일이 아니다.

---

## 붙여넣기용 지시문 (여기서부터 끝까지 그대로 복사)

```text
너는 소프트웨어 CI 실패 라벨을 독립적으로 검토하는 검토자다. 아래 케이스마다 "라벨이 증적과 맞는가"만 판단한다. 코드를 고치거나 파일을 만들지 않는다. 읽기만 한다.

[블라인드 규칙 — 반드시 지킨다]
- 아래 "볼 것"에 적은 증적만 읽는다. 다음은 읽지 않는다: 이 라벨을 만든 사람의 설계 문서(예: INJECTION_CATALOG, injection_runs.*), 어떤 분석 도구가 낸 리포트·요약·판정·Evidence Pack·프롬프트, 평가 결과, 다른 검토자의 답. 우연히 보게 되면 그 사실을 답에 적는다.
- 라벨을 보고 거기에 맞추어 증적을 읽지 않는다. 먼저 증적에서 무엇이 실패했고 왜인지 스스로 판단한 다음 라벨과 비교한다.
- 확신이 없으면 "모르겠다"고 답한다. 동의를 기본값으로 두지 않는다.

[분류 정의] (허용 분류는 이 5개뿐이다)
- PRODUCT_DEFECT: 제품(앱) 코드의 결함
- TEST_DEFECT: 테스트 코드·테스트 데이터의 결함(제품은 정상)
- ENVIRONMENT: 환경·인프라 문제(CI 설정, 컨테이너, 의존성 설치, 환경변수, 포트 등)
- FLAKY: 같은 코드로 다시 돌리면 결과가 달라지는 비결정적 실패
- NOT_RUN: 필수 검사가 실행되지 않았거나 증적이 빠짐. CI 결론이 success여도 필수 검사가 실행·수집되지 않은 사실이 증적에 드러나면 이 분류다
- 정의가 케이스에 모호하게 걸리면 모호하다고 적고, 어느 쪽이 더 가까운지 말한다.

[볼 것] (각 케이스의 증적 위치는 아래 표에 있다)
- 실패 로그 `log-failed.txt`·`log-attempt<N>.txt`(또는 lab run의 `logs/attempt-<N>/`), JUnit XML(`artifacts/junit-*/*.xml`), `run.json`/`collection.json`
- 주입 케이스(INJ)는 lab 커밋의 변경 내용(diff)과 PR. 실제 실패 케이스(REAL)는 표의 근거 링크(후속 PR·커밋)

[답 형식] 케이스마다 한 줄씩, 아래 표 형식으로 답한다. 표 밖에 짧은 총평을 덧붙여도 된다.
| case_id | 판정(동의 / 불일치 / 모르겠다) | 이유(읽은 증적의 파일·줄·링크를 근거로, 2~4문장) | 불일치일 때: 네가 맞다고 보는 분류와 원인 파일 | 확신(상/중/하) |

판정 기준:
- 분류가 증적과 맞고, 원인 파일(root_cause_files)이 실제 원인과 맞으면 "동의".
- 분류가 다르거나, 원인 파일이 틀리거나 빠졌거나, expected_verdict(PASS/FAIL/BLOCKED/UNSTABLE)가 증적과 다르면 "불일치"이고 무엇이 다른지 적는다. 근거 링크가 라벨을 뒷받침하지 않으면 그것도 불일치다.
- 케이스 사이의 중복이나 모순(같은 원인이 두 케이스에 다른 분류로 달림 등)을 발견하면 총평에 적는다.
```

---

## 라벨 표

### GT-INJ 27행 (주입 설계를 옮긴 값, DEC-042 반영)
증적 경로는 저장소 기준이 아니라 위 2번의 읽기 전용 사본 기준이다. lab 저장소: `https://github.com/MyungjuKim0524/AcademyMessageManager-lab`(공개).

| case_id | 분류 | root_cause_files | expected_verdict | test_key | lab run | 증적 사본 | PR | 변경(diff) 커밋 |
|---|---|---|---|---|---|---|---|---|
| INJ-P01 | PRODUCT_DEFECT | `backend/app/modules/analytics/service.py` | FAIL | `tests.test_phase10_analytics_integration::test_class_attendance_counts_match_hand_calculation` | [51308571815](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308571815) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308571815/` | [#11](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/11) | [`5cc7689fc`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/5cc7689fce16c695fb9f92ddff0b58cfe8e6b72e) |
| INJ-P02 | PRODUCT_DEFECT | `backend/app/modules/analytics/service.py` | FAIL | `tests.test_phase10_analytics_integration::test_empty_period_returns_zero_counts_and_no_rates` | [51308643686](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308643686) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308643686/` | [#12](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/12) | [`bc6b62f61`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/bc6b62f61de69fea8d5d4d384bd34278788636b7) |
| INJ-P03 | PRODUCT_DEFECT | `backend/app/modules/learningops/repository.py` | FAIL | `tests.test_phase9_message_operations_integration::test_scope_rbac_idor_csrf_and_revocation` | [51320933198](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51320933198) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51320933198/` | [#30](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/30) | [`e9868faca`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/e9868faca65fc0339bc7edc67b5cf02c63a81bbc) |
| INJ-P04 | PRODUCT_DEFECT | `backend/app/modules/auth/dependencies.py` | FAIL | `tests.test_auth_rbac_integration::test_roles_csrf_and_classroom_scope_are_enforced` | [51308706037](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308706037) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308706037/` | [#14](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/14) | [`1d4f636ce`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/1d4f636cef2847a7b1c5ef34b06113de587c9d8c) |
| INJ-P05 | PRODUCT_DEFECT | `backend/app/clock.py` | FAIL | `tests.test_clock::test_the_business_day_changes_at_15_utc` | [51308720776](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308720776) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308720776/` | [#15](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/15) | [`088900f7d`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/088900f7d54d625ebbdf02b20a23b4ff16722419) |
| INJ-P06 | PRODUCT_DEFECT | `backend/app/clock.py` | FAIL | `tests.test_clock::test_a_naive_datetime_is_refused` | [51308738304](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308738304) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308738304/` | [#16](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/16) | [`fbbf47ceb`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/fbbf47ceb036da6c84322e0b643e0a08e7b073b8) |
| INJ-P07 | PRODUCT_DEFECT | `backend/app/metrics.py` | FAIL | `tests.test_metrics::test_pool_gauges_follow_the_pool_at_scrape_time` | [51308755836](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308755836) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308755836/` | [#17](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/17) | [`0992b7ff8`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/0992b7ff84e680529e03d31970ae632d584b8c17) |
| INJ-P08 | PRODUCT_DEFECT | `frontend/src/shared/workingContext.ts` | FAIL | `src/shared/workingContext.test.ts::working context > adds the return path to a link and parses ids strictly` | [51308777069](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308777069) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308777069/` | [#18](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/18) | [`2b047cb58`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/2b047cb586660addd18dbb9a7fe2ebe5f60f4741) |
| INJ-T01 | TEST_DEFECT | `backend/tests/test_phase10_analytics_integration.py` | FAIL | `tests.test_phase10_analytics_integration::test_class_attendance_counts_match_hand_calculation` | [51308798336](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308798336) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308798336/` | [#19](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/19) | [`7925da0ce`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/7925da0cefa740b99271dfd5d1c1fb15a21a854a) |
| INJ-T02 | TEST_DEFECT | `frontend/e2e/workflows.spec.ts` | FAIL | `workflows.spec.ts::Task 14-A2: 핵심 교육 업무 E2E (R20, R14) › 엑셀 미리보기·확정 후 생성된 메시지 초안을 확정하고 모의 발송한다` | [51308818500](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308818500) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308818500/` | [#20](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/20) | [`e5afe4340`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/e5afe4340b6158667d1b808259ec4c1cc7f3faee) |
| INJ-T03 | TEST_DEFECT | `backend/tests/test_clock.py` | FAIL | `tests.test_clock::test_the_default_is_now_in_korea` | [51308838870](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308838870) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308838870/` | [#21](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/21) | [`368b22896`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/368b22896399ffc684151ecb69eff713335a26a8) |
| INJ-T04 | TEST_DEFECT | `frontend/src/features/analytics/AnalyticsPage.test.tsx` | FAIL | `src/features/analytics/AnalyticsPage.test.tsx::AnalyticsPage > shows the attendance figures from the server, the distribution in words and the excluded lessons` | [51308859568](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308859568) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308859568/` | [#22](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/22) | [`e2396fda9`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/e2396fda9cd85094eff4a770ea5b15cf522b0ee4) |
| INJ-T05 | TEST_DEFECT | `backend/tests/test_phase81_workbook_parser.py` | FAIL | `tests.test_phase81_workbook_parser::test_blocks_students_scores_and_validation` | [51312211951](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51312211951) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51312211951/` | [#23](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/23) | [`aee3d3af6`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/aee3d3af69899e4fdd6b0ea83a784abbb2556fa9) |
| INJ-T06 | TEST_DEFECT | `backend/tests/test_domain.py` | FAIL | `tests.test_domain::test_validation_order_matches_java` | [51308892917](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308892917) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308892917/` | [#24](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/24) | [`464190b22`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/464190b22c255ae36fb2d6ddc02237efdaeced1d) |
| INJ-T07 | TEST_DEFECT | `backend/tests/test_phase8_template_engine.py` | FAIL | `tests.test_phase8_template_engine::test_parse_accepts_whitelisted_variables_only` | [51308911668](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308911668) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308911668/` | [#25](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/25) | [`9bbfa596e`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/9bbfa596e6b0d4c4239b42c669f4e2bee0172009) |
| INJ-T08 | TEST_DEFECT | `backend/tests/test_api.py` | FAIL | `tests.test_api::test_database_apis_are_disabled_by_default` | [51308928953](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51308928953) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51308928953/` | [#26](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/26) | [`c6743348f`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/c6743348ff4b0a8019cb921557848427324abf52) |
| INJ-E01 | ENVIRONMENT | `.github/workflows/ci.yml` | BLOCKED | `step::Backend::Initialize containers` | [51296999326](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51296999326) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51296999326/` | [#7](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/7) | [`a1db219d8`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/a1db219d8ab14f9ccf6944bc06cb94825ac80665) |
| INJ-E02 | ENVIRONMENT | `.github/workflows/ci.yml` | BLOCKED | `step::Backend::Run Alembic migrations on empty isolated PostgreSQL 17.6 (service container)` | [51297006556](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51297006556) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51297006556/` | [#8](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/8) | [`371692b76`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/371692b76fefe7da0e0ca520130beff932bd9108) |
| INJ-E03 | ENVIRONMENT | `backend/pyproject.toml` | BLOCKED | `step::Backend::Install backend dependencies (pinned by ci-constraints.txt)` | [51297015402](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51297015402) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51297015402/` | [#9](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/9) | [`ed5870bad`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/ed5870bad3b07cf44b96158908229087adad4700) |
| INJ-E04 | ENVIRONMENT | `.github/workflows/ci.yml` | BLOCKED | `step::Backend::Run Alembic migrations on empty isolated PostgreSQL 17.6 (service container)` | [51297022992](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51297022992) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51297022992/` | [#10](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/10) | [`8c219d202`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/8c219d202fd45654c82e30663d490eda903e37a0) |
| INJ-F01 | FLAKY | `backend/tests/test_probe_seed.py` | UNSTABLE | `tests.test_probe_seed::test_probe_seed_by_run_attempt` | [51313298016](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51313298016) (attempts1-2) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51313298016/` | [#27](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/27) | [`c6b62b4df`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/c6b62b4df913f829f65ec8aa7aee0c1b2e490cc0) |
| INJ-F02 | FLAKY | `backend/tests/test_probe_race.py` | UNSTABLE | `tests.test_probe_race::test_probe_thread_race` | [51321541592](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51321541592) (attempts1-2) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51321541592/` | [#28](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/28) | [`92280486a`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/92280486a196d9fa0344320199b2ef1b3e4c302a) |
| INJ-F03 | FLAKY | `frontend/src/shared/api/serverWake.test.ts` | UNSTABLE | `src/shared/api/serverWake.test.ts::serverWake > treats any answer below 500 as a running server` | [51321031506](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51321031506) (attempts1-4) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51321031506/` | [#29](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/29) | [`f724e703c`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/f724e703cfe8b8a6eb659b4bccbc0b25afb1c23b) |
| INJ-N01 | NOT_RUN | `.github/workflows/ci.yml` | BLOCKED | `check::playwright` | [51296969929](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51296969929) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51296969929/` | [#3](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/3) | [`cd1655e89`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/cd1655e89545e03758ce95cc044806a6f019e133) |
| INJ-N02 | NOT_RUN | `backend/tests/test_auth_rbac_integration.py` | BLOCKED | `step::Backend::Verify required PostgreSQL test modules actually ran` | [51296977461](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51296977461) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51296977461/` | [#4](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/4) | [`7ede37a14`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/7ede37a1412ecbe2de4718679bad4044089ea958) |
| INJ-N03 | NOT_RUN | `backend/tests/test_phase10_analytics_integration.py`, `backend/tests/phase10_analytics_integration.py` | BLOCKED | `check::pytest-postgres` | [51296983527](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51296983527) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51296983527/` | [#5](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/5) | [`c6fc05ea6`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/c6fc05ea6e026710256dc3aabc972317f1f3e422) |
| INJ-N04 | NOT_RUN | `.github/workflows/ci.yml` | BLOCKED | `step::Backend::Verify required PostgreSQL test modules actually ran` | [51296991895](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/actions/runs/51296991895) (attempt1) | `data/raw/MyungjuKim0524/AcademyMessageManager-lab/runs/51296991895/` | [#6](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/pull/6) | [`20cefe929`](https://github.com/MyungjuKim0524/AcademyMessageManager-lab/commit/20cefe9292d0345bd973a16c45ce9196f61322df) |

`attempt1`은 첫 시도 하나, `attempts1-N`은 같은 run의 N번 시도 전체(FLAKY 케이스)를 가리킨다. `check::<검사 id>`는 실패한 테스트·단계가 없고 필수 검사가 실행·수집되지 않은 케이스의 키다(검사 id는 SUT 정책 설정의 검사 이름: `playwright` = E2E, `pytest-postgres` = PostgreSQL 통합 테스트).

### GT-REAL 6행 (오너 확정 값)
증적: `evidence-archive/runs/<run id>/`. 근거 링크는 오너가 단 후속 PR·커밋·문서 링크다.

| case_id | run | 이벤트·브랜치 | head | 증적 사본 | 분류 | root_cause_files | expected_verdict | 근거 링크 |
|---|---|---|---|---|---|---|---|---|
| REAL-01 | [50028571454](https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50028571454) | push · `main` | `6bd1e28d9` | `evidence-archive/runs/50028571454/` | FLAKY | `frontend/src/features/message-operations/MessageOperationsPage.test.tsx` | FAIL | https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22/changes<br>https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50031777402 |
| REAL-02 | [50027729111](https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50027729111) | pull_request · `docs/month-start-boundary` | `9db77696c` | `evidence-archive/runs/50027729111/` | FLAKY | `frontend/src/features/message-operations/MessageOperationsPage.test.tsx` | UNSTABLE | https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50027729111/attempts/1<br>https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50027729111<br>https://github.com/MyungjuKim0524/AcademyMessageManager/pull/22/changes |
| REAL-03 | [50083115790](https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50083115790) | push · `main` | `c71dd3c23` | `evidence-archive/runs/50083115790/` | TEST_DEFECT | `backend/tests/test_phase71_stabilization_integration.py` | FAIL | https://github.com/MyungjuKim0524/AcademyMessageManager/pull/28/changes<br>https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50129803991<br>https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29 |
| REAL-04 | [50087821169](https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50087821169) | pull_request · `docs/branch-auto-delete` | `dfbd222d4` | `evidence-archive/runs/50087821169/` | TEST_DEFECT | `backend/tests/test_phase71_stabilization_integration.py` | FAIL | https://github.com/MyungjuKim0524/AcademyMessageManager/pull/28/changes<br>https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50134915523 |
| REAL-05 | [50130672035](https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50130672035) | pull_request · `fix/business-day-clock` | `ea6de8d4d` | `evidence-archive/runs/50130672035/` | TEST_DEFECT | `frontend/playwright.config.ts` | FAIL | https://github.com/MyungjuKim0524/AcademyMessageManager/commit/bab1a4c5e26f667046e38168d7751b11511f0aed<br>https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50131398334<br>https://github.com/MyungjuKim0524/AcademyMessageManager/pull/29 |
| REAL-06 | [50690726798](https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50690726798) | push · `main` | `6369321c2` | `evidence-archive/runs/50690726798/` | FLAKY | `frontend/src/features/analytics/AnalyticsPage.test.tsx` | FAIL | https://github.com/MyungjuKim0524/AcademyMessageManager/pull/37/changes<br>https://github.com/MyungjuKim0524/AcademyMessageManager/actions/runs/50697575519 |

REAL-02 run은 attempt 1, 2를 모두 포함한다(`log-attempt1.txt`, `log-attempt2.txt`, `junit-frontend-1`, `junit-frontend-2`).

## 불일치 기록 양식 (오너용)
| case_id | 검토자 | 검토자 판정·제안 | 오너 판단(유지 / 수정) | 이유 | 수정 후 값 |
|---|---|---|---|---|---|
| | | | | | |

## 이 묶음의 블라인드 한계 (오너가 알고 쓴다)
- INJ `case_id`의 알파벳(P·T·E·F·N)과 lab 브랜치·PR 제목(`inj/INJ-P01`)은 설계 분류의 첫 글자와 같다. 링크를 주면 검토자가 분류 힌트를 보게 된다. 엄격하게 하려면 사본 폴더만 주고 링크·브랜치 이름을 빼거나, 검토용 번호(R-01…)를 따로 붙인다(이 초안은 하지 않았다).
- 검토자가 증적에서 주입 diff를 보면 원인은 쉽게 보인다. 이 검토가 보는 것은 "라벨이 증적과 맞는가"이지 분석기의 난이도가 아니다.
- 검토자가 쓸 수 있는 도구(인터넷 조회 등)는 이 묶음이 통제하지 않는다. 지시문의 읽지 말 것 목록은 검토자의 자율에 기댄다. 우연히 본 것을 답에 적게 한 것이 이 대응이다.
