# QA 실패 분석 리포트

리포트 형식: `report-1`

## 1. 판정

- run: `1000001`
- 판정: **FAIL**
- 검사 3개: FAIL 2 · PASS 1
- 규칙 버전 `judge-synthetic-1` · 정책 버전 `policy-synthetic-1`
- 판정과 검사 상태는 결정적 규칙이 정했다. LLM 분석은 이를 바꾸지 않는다.

## 2. 미실행·불안정

- 미실행·불안정 항목 없음

## 3. 사실 (결정적)

**검사 결과**
- `backend-unit` (필수): **FAIL** · 케이스 40: 통과 39 / 실패 1 / 오류 0 / 건너뜀 0
- `backend-postgres` (필수): **FAIL** · 케이스 12: 통과 10 / 실패 2 / 오류 0 / 건너뜀 0
- `frontend-vitest` (필수): **PASS** · 케이스 25: 통과 24 / 실패 0 / 오류 0 / 건너뜀 1

**실패 클러스터 (규칙 분류)**
- C1 `pytest::tests/unit/test_template_render.py::TestRenderTemplate::test_replaces_all_placeholders` · 도구 pytest · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)
  - 사실: 검사 FAIL · 시도 1회차 FAILED · base PASSED · 변경 파일 2개
- C2 `tests.integration.test_repo.TestRepo.test_insert` · 도구 pytest · 발생 2회 · 종류 test
  - 규칙 분류: **ENVIRONMENT** (규칙 `env:connection_refused`)

## 4. 원인 후보 (LLM)

아래 내용은 LLM이 제안한 **후보**이며 확인된 사실이 아니다. 형식과 근거 ref 실존만 검사했고, 근거가 가설을 뒷받침하는지는 사람이 확인한다.

### C1
- 대상: `pytest::tests/unit/test_template_render.py::TestRenderTemplate::test_replaces_all_placeholders`
- 상태: LLM 분석 **ACCEPTED** — 검증 통과 · 시도 1회
  - 분류 후보: **PRODUCT_DEFECT** (후보, 확인되지 않음) · 신뢰도 **HIGH** (LLM 자체 평가)
  - 가설 (후보): `E3 stops after the first placeholder, so {course} stays unreplaced (E1).`
  - 의심 파일 (후보): `backend/app/services/template_render.py`
  - 근거 ref: [E1](#c1-e1), [E3](#c1-e3)
  - 다음 확인 (후보): `Remove the break in E3 and rerun the template test.`
  - 근거 목록 (pack)
    - <a id="c1-e1"></a>**E1** · failure_message · `junit:pytest-backend.xml#TestRenderTemplate::test_replaces_all_placeholders` ← 후보가 인용
    - <a id="c1-e2"></a>**E2** · stack_excerpt · `junit:pytest-backend.xml#TestRenderTemplate::test_replaces_all_placeholders`
    - <a id="c1-e3"></a>**E3** · diff_hunk · `git:3f9a1c2..8b7d4e0:backend/app/services/template_render.py` ← 후보가 인용
    - <a id="c1-e4"></a>**E4** · test_source · `git:8b7d4e0:tests/unit/test_template_render.py#L15-L25` (범위의 마지막 줄은 일부일 수 있음)

## 5. 판단 보류·미검증

**판단 보류 (TO_INVESTIGATE)**
- 보류 항목 없음

**미검증**
- LLM 후보의 가설과 의심 파일은 실행으로 확인하지 않았다.
- 규칙 분류와 판정은 결정적 규칙의 결과이며, 원인 확인은 별개다.
- `source`의 끝 `...`은 잘림 표식이고 `junit:<파일>#...`은 이름이 빠진 형태다. 줄 범위(`#L<a>-L<b>`)의 마지막 줄은 일부일 수 있다.
- `log:` 근거의 줄 번호는 그 step 출력 기준(명령 echo 블록 제외)이며, 보관된 log 파일(`log-attempt<N>.txt`)의 줄 번호가 아니다.
