# 평가 결과 — QA Agent 분석 성능 (v1.0)

상태: **확정, 최종 독립 검수 REV-039 PASS**(REVISE 문구 1회차 뒤, T-403, DEC-048 3) | 작성: 2026-12-28 | 연결: EVALUATION_PLAN v1.0(FRZ-001), PRD AC-031~033·AC-049·AC-050, VERIFICATION MEAS-003·MEAS-004·MEAS-005·SIM-001

> 이 문서는 VERIFICATION의 측정 기록을 외부 독자용으로 모은 것이다. 수치의 원본은 VERIFICATION이고 두 문서가 다르면 VERIFICATION이 맞다. 주 결과는 **v1.0 규칙 그대로의 test split 실행(MEAS-004)**이다. v1.1 규칙 시뮬레이션(SIM-001)과 B0 수동 분석(MEAS-005)은 성격이 다르므로 따로 표시한다.

## 1. 한눈에 보기
- **False PASS 0**: test split 24건에서 QA Agent(B3)는 실패·미실행·불안정을 통과로 보고하지 않았다. CI 화면 그대로(B-CI)는 4건을 통과로 보였다(재시도로 통과한 flaky 3, E2E job이 skip된 run 1)
- **분류**: B3 macro-F1 **0.72**, 규칙만(B1) 0.45, 원본 로그 끝부분을 준 LLM(B2) 0.61
- **원인 파일**: B3 hit@1 **0.92**(PRODUCT·TEST 13건), B2 0.10
- **불리한 결과**: 실제 실패(GT-REAL) 6건에서는 B3 정확도 **1/6**(B1과 같다)이다. test 24건 중 B3이 잘못 분류한 5건(주입 2, 실제 3)은 3회 모두 같은 답이었다(체계적 오류). 실제 실패의 나머지 2건은 근거 부족으로 기권했다
- **해석 범위**: 단일 SUT, 단일 모델, test 24건, 튜닝 0회. 일반화하지 않는다

## 2. 측정 환경과 고정값
| 항목 | 값 |
|---|---|
| 실행 위치 | 로컬 1대(Windows 11, PowerShell 5.1), 오너 실행 |
| LLM | be-myagent 릴리즈 **v0.2**, 모델 `claude-opus-5-5`, 프롬프트 `triage-v1` |
| test 실행 | 2026-12-27 21:36:53~21:58:25 KST, 기준 커밋 `086db6b` |
| dev 실행 | 2026-12-27 20:08:40~20:11:35 KST, 기준 커밋 `fd36ea9` |
| 평가 계획 | EVALUATION_PLAN v1.0, sha256 `957580b7…`(FRZ-001) |
| 라벨·split | `gt-v1.jsonl` sha256 `fae51443…`, `splits-v1.json` `0f359c4a…`(REV-031 동결) |
| test 출력 | predictions `616ec820…`(rows 192), 채점 결과 `d6bec0aa…`(두 번 채점해 바이트 동일, AC-032) |
| 채점 | scorer·schema 4, `split_cases` 24, `excluded_no_base_diff` 0, `cluster_limit_cases` 0, `rule_to_investigate_cases` 0 |
| 호출 | test 165회(B2 51, B3 114) 모두 ACCEPTED, 재시도 0, NO_BASE_DIFF 0. 플랫폼 모니터링 호출 수 165 = 200 응답 165 |

## 3. 데이터셋과 조건
- **GT-INJ**: 오너 소유 SUT의 공개 복사본(lab fork)에 결함 27건을 주입하고 CI를 돌렸다. 9건(1/3)은 분석기 정보를 받지 않은 다른 계열 에이전트가 독립 설계했다(`authored_by=INDEPENDENT`, AC-049). 분류별 층화로 dev 9건, test 18건
- **GT-REAL**: SUT 실제 CI 실패 5건 + 같은 SHA 재시도 1건. 전부 test. 라벨은 후속 수정 PR·커밋 근거로 오너가 달았다
- **라벨 검토**: 다른 계열 에이전트 2개(Codex, Antigravity)가 분석기 출력 없이 블라인드로 검토했다(REV-031). GT-INJ 27건은 두 검토자 모두 동의
- **test split = 24건**(GT-INJ 18 + GT-REAL 6). dev split 9건은 실행했지만 튜닝에 쓰지 않았다(아래 §8)

| 조건 | 입력 | 반복 |
|---|---|---|
| B-CI | GitHub Actions run conclusion 그대로 | 1 |
| B0 | 오너가 GitHub 화면만 보고 수동 분류(층화 6건, 참고치) | 1 |
| B1 | QA Agent 규칙만. 규칙으로 분류되지 않으면 TO_INVESTIGATE | 1 |
| B2 | 같은 LLM 릴리즈에 정제한 **원본 실패 로그 끝부분**(B3과 같은 크기 상한)을 근거 하나로 입력 | 3 |
| B3 | QA Agent 전체: 규칙 → Evidence Pack → 입력 가드레일 → LLM → 출력 가드레일 | 3 |

B2와 B3은 같은 릴리즈·같은 시간대·순차 호출이다. 두 조건의 차이는 LLM 입력 구성 하나뿐이다.

## 4. 주 결과 (MEAS-004, test split 24건)

| 조건 | macro-F1 | 정확도 | 기권률 | 선택 정확도 | 근거 유효율 | hit@1 | hit@3 | 일관성 | False PASS | 지연 p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|
| B-CI | – | – | – | – | – | – | – | – | **4** | – |
| B1 | 0.45 | 0.29 | 0.71 | 1.00 | – | – | – | – | 0 | – |
| B2 | 0.61 | 0.43 | 0.57 | 1.00 | 1.00 | 0.10 | 0.10 | 0.96 | 0 | 8,721~9,352 / 10,683~12,074ms |
| B3 | **0.72** | **0.71** | 0.08 | 0.77 | 1.00 | **0.92** | 0.92 | 1.00 | **0** | 7,519~8,450 / 12,398~13,533ms |

- B2·B3은 3회 평균, 지연은 반복별 범위다. 정확도는 TO_INVESTIGATE를 오답으로 센다. hit@k 대상은 PRODUCT·TEST 13건
- 근거 유효율 = ACCEPTED / 보낸 시도 전체. B2 51회·B3 114회 모두 ACCEPTED(REJECTED_UNGROUNDED·PROVIDER_ERROR·BLOCKED_BY_GUARDRAIL 0)
- 보조: 케이스 단위 규칙 처리 비율 0.29(7/24), 클러스터 단위 LLM 호출 절감률 0.14, 입력 압축률 B3 13.7배·B2 11.6배(LLM 경로 17건)
- B-CI False PASS 4건: INJ-F01·INJ-F03·REAL-02(재시도로 통과한 flaky), INJ-N01(E2E job skipped인데 run success)

**연구 질문별 읽기**(n이 작아 방향만 본다)
- RQ1(False PASS): B-CI 4 → B3 0
- RQ3(Evidence Pack 대 원본 로그): 같은 LLM에서 B3 0.72 대 B2 0.61, hit@1 0.92 대 0.10. B2는 답한 것은 모두 맞았지만(선택 정확도 1.00) 기권이 57%다
- RQ4(LLM 기여): B1 0.45 → B3 0.72. B1은 PRODUCT·TEST를 하나도 분류하지 못한다(설계상 LLM 경로)

## 5. 클래스별 (test, 3회 같음)

| 분류 | 지지 | B1 P/R/F1 | B2 P/R/F1 (r1·r2·r3) | B3 예측·정답 | B3 P/R/F1 |
|---|---|---|---|---|---|
| PRODUCT_DEFECT | 5 | –/0.00/0.00 | 1.00/0.20·0.20·0.40/0.33·0.33·0.57 | 6·5 | 0.83/1.00/0.91 |
| TEST_DEFECT | 8 | –/0.00/0.00 | 1.00/0.25/0.40 | 6·5 | 0.83/0.63/0.71 |
| ENVIRONMENT | 3 | 1.00/1.00/1.00 | 1.00/1.00/1.00 | 4·3 | 0.75/1.00/0.86 |
| FLAKY | 5 | 1.00/0.60/0.75 | 1.00/0.60/0.75 | 5·3 | 0.60/0.60/0.60 |
| NOT_RUN | 3 | 1.00/0.33/0.50 | 1.00/0.33/0.50 | 1·1 | 1.00/0.33/0.50 |

## 6. 출처·설계자별 (test, 정확도 / macro-F1, B2·B3은 3회 평균)

| 묶음 | n | B1 | B2 | B3 |
|---|---|---|---|---|
| GT-INJ | 18 | 0.33 / 0.50 | 0.52 / 0.70 | 0.89 / 0.85 |
| GT-REAL | 6 | 0.17 / 0.25 | 0.17 / 0.25 | **0.17 / 0.11** |
| OWNER 설계 | 12 | 0.33 / 0.53 | 0.53 / 0.73 | 0.92 / 0.90 |
| INDEPENDENT 설계 | 6 | 0.33 / 0.40 | 0.50 / 0.53 | 0.83 / 0.73 |

- 독립 설계분이 OWNER 설계분(분석기를 만든 쪽, §13)보다 낮게 보이지만 n=6·12라 원인을 단정하지 않는다(EVALUATION_PLAN §6)
- 묶음별 macro-F1은 그 묶음의 정답·예측에 나온 클래스만 평균한다(채점기 구현). GT-REAL은 B1·B2가 2개, B3이 3개 클래스 평균이라 조건 간 비교는 정확도(모두 1/6)로 본다. 5개 클래스 고정 평균은 B1 0.10·B2 0.10·B3 0.07이다(REV-039 SF-3)
- 정정: MEAS-004 본문의 B3 OWNER macro-F1 "0.91"은 반올림 오기이고 채점 결과 값은 0.905(→ 0.90)다

## 7. 케이스별 (✗ 오답, TI = TO_INVESTIGATE)

| 케이스 | 경로 | 정답 분류 / 기대 판정 | B-CI | B1 | B2 (r1·r2·r3) | B3 (r1·r2·r3) |
|---|---|---|---|---|---|---|
| INJ-E01 | RULE | ENV / BLOCKED | FAIL | ENV | ENV·ENV·ENV | ENV·ENV·ENV |
| INJ-E02 | RULE | ENV / BLOCKED | FAIL | ENV | ENV·ENV·ENV | ENV·ENV·ENV |
| INJ-E04 | RULE | ENV / BLOCKED | FAIL | ENV | ENV·ENV·ENV | ENV·ENV·ENV |
| INJ-F01 | RULE | FLAKY / UNSTABLE | PASS (False PASS) | FLAKY | FLAKY·FLAKY·FLAKY | FLAKY·FLAKY·FLAKY |
| INJ-F03 | RULE | FLAKY / UNSTABLE | PASS (False PASS) | FLAKY | FLAKY·FLAKY·FLAKY | FLAKY·FLAKY·FLAKY |
| INJ-N01 | RULE | NOT_RUN / BLOCKED | PASS (False PASS) | NOT_RUN | NOT_RUN·NOT_RUN·NOT_RUN | NOT_RUN·NOT_RUN·NOT_RUN |
| INJ-N02 | LLM | NOT_RUN / BLOCKED | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST✗·TEST✗·TEST✗ |
| INJ-N04 | LLM | NOT_RUN / BLOCKED | FAIL | TI✗ | TI✗·TI✗·TI✗ | ENV✗·ENV✗·ENV✗ |
| INJ-P01 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·PROD | PROD·PROD·PROD |
| INJ-P02 | LLM | PROD / FAIL | FAIL | TI✗ | PROD·PROD·PROD | PROD·PROD·PROD |
| INJ-P03 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD·PROD·PROD |
| INJ-P04 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD·PROD·PROD |
| INJ-P07 | LLM | PROD / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD·PROD·PROD |
| INJ-T01 | LLM | TEST / FAIL | FAIL | TI✗ | TEST·TEST·TEST | TEST·TEST·TEST |
| INJ-T02 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST·TEST·TEST |
| INJ-T04 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST·TEST·TEST |
| INJ-T06 | LLM | TEST / FAIL | FAIL | TI✗ | TEST·TEST·TEST | TEST·TEST·TEST |
| INJ-T08 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TEST·TEST·TEST |
| REAL-01 | LLM | FLAKY / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TI✗·TI✗·TI✗ |
| REAL-02 | RULE | FLAKY / UNSTABLE | PASS (False PASS) | FLAKY | FLAKY·FLAKY·FLAKY | FLAKY·FLAKY·FLAKY |
| REAL-03 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | FLAKY✗·FLAKY✗·FLAKY✗ |
| REAL-04 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | FLAKY✗·FLAKY✗·FLAKY✗ |
| REAL-05 | LLM | TEST / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | PROD✗·PROD✗·PROD✗ |
| REAL-06 | LLM | FLAKY / FAIL | FAIL | TI✗ | TI✗·TI✗·TI✗ | TI✗·TI✗·TI✗ |

run별 base(push = 직전 성공 run head, PR = merge-base)는 실행 기록 `run.json`에 있다(24건 모두 base 있음: PR merge-base 21, push 3).

## 8. 오류 분석 (결과를 본 뒤의 사후 분석, 튜닝에 쓰지 않음)
- **NOT_RUN을 원인 분류로 답함(INJ-N02→TEST, INJ-N04→ENV)**: 결정적 층은 이미 필수 PostgreSQL 모듈 미실행으로 판정(BLOCKED)했다. 실패 step이 검증 step이라 LLM 경로로 갔고, LLM은 "왜 안 돌았나"(skip 마커, `--ignore`)를 맞게 짚은 뒤 그 원인의 분류를 답했다. NOT_RUN이 원인 분류보다 앞선다는 규칙이 규칙 층과 프롬프트 어디에도 없다
- **시간 의존 테스트를 FLAKY로 답함(REAL-03·REAL-04)**: LLM은 테스트의 '오늘'과 DB 날짜가 하루 어긋난 것을 정확히 짚었고 의심 파일도 정답이다. 라벨은 고정되지 않은 날짜에 기대는 TEST_DEFECT다. 재실행 통과 근거 없이 FLAKY로 답하지 말라는 정의가 없다
- **원인 파일이 pack에 없음(REAL-05→PROD)**: 정답 원인(`frontend/playwright.config.ts`)은 이 run의 변경 파일이 아니라 pack에 없었다. pack 안의 기준일 처리 변경 파일 3개를 LLM이 제품 결함으로 답했다. 변경 파일 중심 pack 설계의 한계다
- **flaky 단발 실패는 기권(REAL-01·REAL-06→TI)**: 한 번 실패한 run만으로는 flaky인지 알 수 없다. 라벨은 뒤의 run 기록으로 정했다. 근거 부족 기권은 설계 의도대로다
- test 24건 중 B3이 잘못 분류한 5건(주입 2, 실제 3)은 3회 모두 같은 답이다(일관성 1.00). 반복으로는 잡히지 않는다. 실제 실패의 나머지 2건(REAL-01·06)은 근거 부족으로 기권했다
- 문구 정정(2026-12-29): 이 절과 §1의 '틀린 5건'이 실제 실패 6건 중 5건으로 읽혀 대상을 밝혔다. 수치는 그대로다
- **dev split에서의 False PASS(INJ-N03)**: test 결과는 아니지만 공개한다. 테스트 파일 이름을 바꿔 PostgreSQL 테스트 13개가 수집되지 않은 run(CI success)을 B1·B3이 PASS로 판정했다(dev B3 False PASS 1, MEAS-003). 수집된 테스트가 줄어든 것은 기준 run과 비교해야 드러나는데, 그 비교기(Comparator, AC-016~018)는 범위 축소로 구현하지 않았다(DEC-048). 카탈로그 설계 때 적어 둔 한계다. **후속(2026-12-31)**: 비교기를 T-303(DEC-051)으로 추가했고, 같은 결함의 lab 새 run에서 `pytest-postgres` 141 → 128·`DISAPPEARED` 13건·`gate_verdict BLOCKED`(Judge `PASS` 유지)를 확인했다(MEAS-007). 위 평가 수치는 동결 그대로다

## 9. B0 수동 분석 (MEAS-005, **참고치**)
측정자는 라벨을 매긴 오너라 정답을 안다. 1건은 기억으로 답을 알았다고 스스로 표시했다. 성능 비교 주장에 쓰지 않는다.

| 항목 | B0(GitHub 화면만) | B3(같은 6건) |
|---|---|---|
| 정확도 | 4/6 (GT-INJ 4/4, GT-REAL 0/2) | 4/6 (같은 2건 오답: REAL-05·REAL-03) |
| 원인 파일 | 미측정(측정지에 경로가 적히지 않음) | – |
| 시간 | 합계 약 10분(분 단위 기록) | LLM 실행 약 29초 + 리포트 읽기 약 8분 |
| 리포트만 보고 납득 | – | LLM 경로 3/3, 규칙 경로 0/3("근거 부실") |

- 분 단위 기록과 n=6이라 시간 차이는 오차 범위로 보고 **시간 단축을 주장하지 않는다**(RQ5 결론 없음)
- 규칙 경로 리포트는 분류와 규칙 이름만 보이고 규칙이 본 사실을 문장·근거 링크로 보여 주지 않는다. 판정은 맞았지만 사용성 문제다(BL-038, MVP 이후)

## 10. v1.1 규칙 시뮬레이션 (SIM-001, **코드 미반영·결과를 본 뒤 만든 규칙·독립 평가 아님**)
§8의 오류 두 가지에 대한 규칙(① pack 검사 상태가 NOT_RUN이면 NOT_RUN, ② LLM이 FLAKY를 답했는데 PASSED attempt가 없으면 TO_INVESTIGATE)을 **저장된 출력에 사후 적용**한 계산이다. 코드·프롬프트·릴리즈는 바꾸지 않았고 새 LLM 호출은 0이다. test 오답에 맞춰 만든 규칙이라 낙관 편향이 있다.

| 조건 | macro-F1 v1.0 → 시뮬레이션 | 정확도 | 기권률 | 선택 정확도 |
|---|---|---|---|---|
| B1 | 0.45 → 0.55 | 0.29 → 0.38 | 0.71 → 0.63 | 1.00 → 1.00 |
| B2 | 0.61 → 0.71 | 0.43 → 0.51 | 0.57 → 0.49 | 1.00 → 1.00 |
| B3 | 0.72 → 0.89 | 0.71 → 0.79 | 0.08 → 0.17 | 0.77 → 0.95 |

- dev split에서는 바뀐 행이 0이다(회귀 없음, 그러나 개선 증거도 아님). GT-REAL B3 정확도는 0.17 그대로다
- 이 값은 성능 주장에 쓰지 않는다. 확인하려면 규칙을 코드에 넣고 새 데이터로 다시 평가해야 한다(향후 과제)

## 11. dev split (MEAS-003, n=9, 튜닝 전 기준선)

| 조건 | macro-F1 | 정확도 | 기권률 | 근거 유효율 | hit@1 | 일관성 | False PASS |
|---|---|---|---|---|---|---|---|
| B-CI | – | – | – | – | – | – | 2 |
| B1 | 0.40 | 0.22 | 0.78 | – | – | – | 1 |
| B3(3회 평균) | 0.80 | 0.89 | 0.11 | 1.00 | 1.00 | 1.00 | 1 |

B2는 dev에서 실행하지 않았다(모델 선택용 실행은 B3만, DEC-043). B1·B3 False PASS 1은 §8의 INJ-N03이다.

상대 경로 답이 출력 가드레일에서 근거 없음으로 거부되는 효과(EVALUATION_PLAN §4 hit@k 비고)는 관찰되지 않았다. dev 27회·test 165회 모두 ACCEPTED이고 REJECTED_UNGROUNDED는 0이다.

## 12. 계획에서 달라진 점
| 계획(EVALUATION_PLAN) | 실제 | 영향 |
|---|---|---|
| Sonnet·Opus 후보를 dev에서 비교해 선택(§5-2) | Sonnet 계열 릴리즈가 운영자 검수에서 반려되어 **Opus 단일 후보**(DEC-025). 모델 비교 없음 | **AC-050 BLOCKED(외부)**. 모델 간 결론 없음 |
| dev에서 프롬프트 튜닝 최대 2회(§5-3) | **튜닝 0회**(DEC-022 날짜 기준). v0.2가 v1.0 역할 | 튜닝 효과 없음, 튜닝 전 성능이다 |
| 평가 계획을 실험 전에 동결 | 라벨 동결(2026-12-26) 뒤, 첫 실제 LLM 실행 전에 v1.0 동결(2026-12-27, FRZ-001). 그 사이 v0.10·v1.0이 PR base 규칙, step 로그 입력, 채점 schema를 바꿨다 | dev의 비 LLM(`none`·`fake`) 실행값은 구현·검수 중에 보았다. 실제 LLM 결과는 동결 전에 보지 않았다 |
| B0는 가능하면 동료가 수행 | 오너가 수행, 분 단위 기록, 원인 파일 미기록 | 참고치. RQ5 결론 없음 |
| 토큰(추정) | 플랫폼 토큰 집계를 받지 않음 | **미측정** |
| 리포트 주장 정확도(리포트 10건 수동 채점) | 하지 않음 | **미측정** |
| RQ6 가드레일 탐지 재현율·오차단율 | 지표로 계산하지 않음. 가드레일은 자동 테스트·퍼징·변이 검사·L3 독립 검수로 검증했다(VERIFICATION 입력 REV-003·006·013·015~018·021, 출력 REV-011). 실제 전송 165회에서 입력 가드레일 차단 0 | 비율 형태의 결과 없음 |
| — | v1.1 규칙을 결과를 본 뒤 시뮬레이션(DEC-047·048) | §10, 성능 주장에 안 씀 |

## 13. 한계
- **단일 SUT**(오너 소유 웹 서비스 1개), **단일 모델**(Opus 계열 1개), **test 24건**(GT-REAL 6건). 신뢰구간 없이 n을 적고 일반화하지 않는다
- 주입 결함 27건 중 18건(2/3, `authored_by=OWNER`)은 분석기를 만든 쪽에서 설계했다(설계자 편향)
  - `OWNER`는 오너 개인이 아니라 "분석기를 만든 쪽"(오너와 구현을 맡은 Claude 세션)이라는 뜻이다. 다른 계열 에이전트(Codex)가 분석기 정보 없이 설계한 9건(`INDEPENDENT`)과 구분하는 표기다
  - 18건 초안은 Claude Code 세션이 썼다(T-202). 오너는 설계 기준(CI가 성공해도 미실행이 증적에 드러나면 NOT_RUN, 카탈로그 형식, INJ-F01 한계)을 승인했고, 동결 전에 27건의 정답을 확인했다(REV-031)
  - 분석기의 LLM도 Claude 계열이라 같은 계열의 편향이 겹칠 수 있다. 1/3 독립 설계와 다른 계열의 블라인드 교차 라벨 검토로 줄였지만 없애지 못한다
  - 정정(2026-12-28): 처음에는 "분석기를 만든 오너가 설계했다"고 적었다. 대화 기록을 대조해 초안 작성자를 바로잡았다
- GT-REAL 성능이 낮다(B3 정확도 1/6). 주입 결함 성능(0.89)은 실제 실패 성능을 대신하지 않는다
- 플랫폼 모델이 조용히 바뀔 가능성은 같은 시간대 실행·릴리즈 기록으로만 대응했다
- **미구현 AC(범위 축소, DEC-048)**: AC-016~018(run 간 비교: 신규 실패·사라진 테스트·새 skip), AC-029(읽기 전용 API), AC-030(웹 화면 3개), AC-038(run 단위 삭제 명령). 이 기능에 기댄 결과는 없다. 사라진 테스트를 못 잡는 한계(INJ-N03)는 AC-016~018 미구현과 연결된다(2026-12-31 T-303으로 AC-016~018 구현, MEAS-007)
  - 추신(2026-12-31, DEC-051): AC-016~018(오프라인 순수 비교기·CLI, DB·웹 제외)은 이 평가 마감 이후 T-303(REV-042 PASS, PR #116)으로 구현·병합했다. 평가 33 run 아티팩트 만료로 사후 재평가는 하지 않았으므로 위 평가 수치·결과는 그대로 유지한다

## 14. 재현
- B-CI·B1은 결정적이다(같은 입력이면 1회 실행 출력이 바이트 동일). 다만 입력인 run 증적이 공개 저장소에 없다. GT-REAL 원본(`evidence-archive/`, 원본 CI 로그)은 Git에서 제외했고, 그 run들의 GitHub artifact는 이미 만료됐다. GT-INJ lab run의 artifact도 짧은 보존 기간 뒤 만료된다. 그래서 **외부 독자가 같은 값을 처음부터 다시 계산할 수는 없다**. 공개된 것은 코드·라벨·split·카탈로그·해시다
- B2·B3 재실행에는 be-myagent 릴리즈 접근이 필요하고, 같은 값이 나온다는 보장은 없다(LLM 비결정성·플랫폼 모델 변경)
- 원시 출력(`data/eval/`)은 실패 로그를 담고 있어 저장소에 올리지 않았다(Git 제외). 해시는 §2와 VERIFICATION에 있다
- 녹화 응답 재생 데모(키·네트워크 없음)는 README의 "재생 데모"를 따른다. 재생 결과는 녹화된 답이며 현재 LLM 성능의 증거가 아니다
