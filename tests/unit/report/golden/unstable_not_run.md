# QA 실패 분석 리포트

리포트 형식: `report-1`

## 1. 판정

- run: `1000001`
- 판정: **UNSTABLE**
- 검사 4개: PASS 2 · NOT_RUN 1 · N/A 1
- 규칙 버전 `judge-synthetic-1` · 정책 버전 `policy-synthetic-1`
- 판정과 검사 상태는 결정적 규칙이 정했다. LLM 분석은 이를 바꾸지 않는다.

## 2. 미실행·불안정

**실행되지 않은 검사**
- `e2e-smoke` (선택): **NOT_RUN** · 사유 `evidence_expired` — 증적(artifact)이 만료됐다
- `lint` (선택): **N/A** · 사유 `job_skipped` — job이 건너뛰어졌다

**판정 사유 (실패 케이스 제외)**
- `check:backend-unit:flaky_candidate:tests.test_flaky.TestFlaky.test_sometimes` — 이전 attempt에서 실패하고 이후 통과(플레이키 후보)
- `check:frontend-vitest:attempt_history_unavailable:1` — 이전 attempt 증적을 비교할 수 없다
- `check:e2e-smoke:evidence_expired` — 증적(artifact)이 만료됐다
- `check:lint:job_skipped` — job이 건너뛰어졌다

## 3. 사실 (결정적)

**검사 결과**
- `backend-unit` (필수): **PASS** · 케이스 40: 통과 40 / 실패 0 / 오류 0 / 건너뜀 0
- `frontend-vitest` (필수): **PASS** · 케이스 25: 통과 25 / 실패 0 / 오류 0 / 건너뜀 0
- `e2e-smoke` (선택): **NOT_RUN**
- `lint` (선택): **N/A**

**실패 클러스터 (규칙 분류)**
- C1 `tests.test_flaky.TestFlaky.test_sometimes` · 도구 pytest · 발생 1회 · 종류 test
  - 규칙 분류: **FLAKY** (규칙 `flaky_attempt_history`)

**재시도 이력 (플레이키 후보, 규칙)**
- `tests.test_flaky.TestFlaky.test_sometimes` · 검사 `backend-unit` · 1회차 FAILED, 2회차 PASSED

## 4. 원인 후보 (LLM)

아래 내용은 LLM이 제안한 **후보**이며 확인된 사실이 아니다. 형식과 근거 ref 실존만 검사했고, 근거가 가설을 뒷받침하는지는 사람이 확인한다.

- LLM 분석 대상 클러스터가 없다 (실패가 없거나 모두 규칙으로 분류됐다).

## 5. 판단 보류·미검증

**판단 보류 (TO_INVESTIGATE)**
- 보류 항목 없음

**미검증**
- LLM 후보의 가설과 의심 파일은 실행으로 확인하지 않았다.
- 규칙 분류와 판정은 결정적 규칙의 결과이며, 원인 확인은 별개다.
- `source`의 끝 `...`은 잘림 표식이고 `junit:<파일>#...`은 이름이 빠진 형태다. 줄 범위(`#L<a>-L<b>`)의 마지막 줄은 일부일 수 있다.
- `log:` 근거의 줄 번호는 그 step 출력 기준(명령 echo 블록 제외)이며, 보관된 log 파일(`log-attempt<N>.txt`)의 줄 번호가 아니다.
