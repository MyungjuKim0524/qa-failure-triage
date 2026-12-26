# QA 실패 분석 리포트

리포트 형식: `report-1`

## 1. 판정

- run: `1000001`
- 판정: **FAIL**
- 검사 1개: FAIL 1
- 규칙 버전 `judge-synthetic-1` · 정책 버전 `policy-synthetic-1`
- 판정과 검사 상태는 결정적 규칙이 정했다. LLM 분석은 이를 바꾸지 않는다.

## 2. 미실행·불안정

- 미실행·불안정 항목 없음

## 3. 사실 (결정적)

**검사 결과**
- `backend-unit` (필수): **FAIL** · 케이스 10: 통과 5 / 실패 3 / 오류 2 / 건너뜀 0

**실패 클러스터 (규칙 분류)**
- C1 `vitest::src/components/__tests__/MessageComposer.test.tsx::MessageComposer::shows send button` · 도구 vitest · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)
  - 사실: 검사 FAIL · 시도 1회차 FAILED · base PASSED · 변경 파일 2개
- C2 `pytest::tests/integration/test_message_repository.py::TestMessageRepository::test_insert_and_fetch` · 도구 pytest · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)
  - 사실: 검사 FAIL · 시도 1회차 FAILED · base PASSED · 변경 파일 1개
- C3 `playwright::e2e/schedule.spec.ts::schedule::creates a weekly class` · 도구 playwright · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)
  - 사실: 검사 FAIL · 시도 1회차 FAILED · base 없음 · 변경 파일 14개
- C4 `pytest::tests/unit/test_template_render.py::TestRenderTemplate::test_replaces_all_placeholders` · 도구 pytest · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)
  - 사실: 검사 FAIL · 시도 1회차 FAILED · base PASSED · 변경 파일 2개
- C5 `uncalled::tests.test_none.TestNone.test_fifth` · 도구 pytest · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)

## 4. 원인 후보 (LLM)

아래 내용은 LLM이 제안한 **후보**이며 확인된 사실이 아니다. 형식과 근거 ref 실존만 검사했고, 근거가 가설을 뒷받침하는지는 사람이 확인한다.

### C1
- 대상: `vitest::src/components/__tests__/MessageComposer.test.tsx::MessageComposer::shows send button`
- 상태: LLM 분석 **REJECTED_UNGROUNDED** — 거부됨(근거가 pack에 없는 답) · 시도 1회 · 마지막 사유 `REF_NOT_IN_PACK`
  - 근거 목록 (pack)
    - <a id="c1-e1"></a>**E1** · failure_message · `junit:vitest.xml#MessageComposer > shows send button`
    - <a id="c1-e2"></a>**E2** · diff_hunk · `git:3f9a1c2..8b7d4e0:frontend/src/components/SendButton.tsx`
    - <a id="c1-e3"></a>**E3** · diff_hunk · `git:3f9a1c2..8b7d4e0:frontend/src/components/__tests__/SendButton.test.tsx`
    - <a id="c1-e4"></a>**E4** · test_source · `git:8b7d4e0:frontend/src/components/__tests__/MessageComposer.test.tsx#L20-L28` (범위의 마지막 줄은 일부일 수 있음)

### C2
- 대상: `pytest::tests/integration/test_message_repository.py::TestMessageRepository::test_insert_and_fetch`
- 상태: LLM 분석 **PROVIDER_ERROR** — 실패(호출 오류) · 시도 1회 · 마지막 사유 `HTTP_400`
  - 근거 목록 (pack)
    - <a id="c2-e1"></a>**E1** · failure_message · `junit:pytest-postgres.xml#TestMessageRepository::test_insert_and_fetch`
    - <a id="c2-e2"></a>**E2** · log_excerpt · `log:backend-postgres/Initialize containers#L41-L46` (범위의 마지막 줄은 일부일 수 있음)
    - <a id="c2-e3"></a>**E3** · log_excerpt · `log:backend-postgres/Run pytest (postgres)#L8-L12` (범위의 마지막 줄은 일부일 수 있음)
    - <a id="c2-e4"></a>**E4** · diff_hunk · `git:3f9a1c2..8b7d4e0:docs/usage.md`

### C3
- 대상: `playwright::e2e/schedule.spec.ts::schedule::creates a weekly class`
- 상태: LLM 분석 **ACCEPTED** — 검증 통과 · 시도 1회
  - 분류 후보: **TO_INVESTIGATE** (후보, 확인되지 않음) · 신뢰도 **LOW** (LLM 자체 평가)
  - 가설 (후보): `E1 shows the weekly class was not created; the pack has nothing else to tell why.`
  - 의심 파일 (후보): 없음
  - 근거 ref: [E1](#c3-e1)
  - 다음 확인 (후보): `Collect the Playwright trace and rerun the schedule spec.`
  - 근거 부족: LLM이 근거가 부족하다고 표시했다
  - 근거 목록 (pack)
    - <a id="c3-e1"></a>**E1** · failure_message · `junit:e2e.xml#schedule > creates a weekly class` ← 후보가 인용

### C4
- 대상: `pytest::tests/unit/test_template_render.py::TestRenderTemplate::test_replaces_all_placeholders`
- 상태: LLM 분석 건너뜀 · 사유 `RUN_CLUSTER_LIMIT`
  - 근거 목록 (pack)
    - <a id="c4-e1"></a>**E1** · failure_message · `junit:pytest-backend.xml#TestRenderTemplate::test_replaces_all_placeholders`
    - <a id="c4-e2"></a>**E2** · stack_excerpt · `junit:pytest-backend.xml#TestRenderTemplate::test_replaces_all_placeholders`
    - <a id="c4-e3"></a>**E3** · diff_hunk · `git:3f9a1c2..8b7d4e0:backend/app/services/template_render.py`
    - <a id="c4-e4"></a>**E4** · test_source · `git:8b7d4e0:tests/unit/test_template_render.py#L15-L25` (범위의 마지막 줄은 일부일 수 있음)

### C5
- 대상: `uncalled::tests.test_none.TestNone.test_fifth`
- 상태: LLM 결과 없음 (미호출 또는 결과가 전달되지 않음)

## 5. 판단 보류·미검증

**판단 보류 (TO_INVESTIGATE)**
- C1 `vitest::src/components/__tests__/MessageComposer.test.tsx::MessageComposer::shows send button` — LLM 분석 **REJECTED_UNGROUNDED** — 거부됨(근거가 pack에 없는 답) · 시도 1회 · 마지막 사유 `REF_NOT_IN_PACK`
- C2 `pytest::tests/integration/test_message_repository.py::TestMessageRepository::test_insert_and_fetch` — LLM 분석 **PROVIDER_ERROR** — 실패(호출 오류) · 시도 1회 · 마지막 사유 `HTTP_400`
- C3 `playwright::e2e/schedule.spec.ts::schedule::creates a weekly class` — LLM이 근거 부족으로 표시했다
- C4 `pytest::tests/unit/test_template_render.py::TestRenderTemplate::test_replaces_all_placeholders` — LLM 분석 건너뜀 · 사유 `RUN_CLUSTER_LIMIT`
- C5 `uncalled::tests.test_none.TestNone.test_fifth` — LLM 결과 없음 (미호출 또는 결과가 전달되지 않음)

**미검증**
- LLM 후보의 가설과 의심 파일은 실행으로 확인하지 않았다.
- 규칙 분류와 판정은 결정적 규칙의 결과이며, 원인 확인은 별개다.
- `source`의 끝 `...`은 잘림 표식이고 `junit:<파일>#...`은 이름이 빠진 형태다. 줄 범위(`#L<a>-L<b>`)의 마지막 줄은 일부일 수 있다.
- `log:` 근거의 줄 번호는 그 step 출력 기준(명령 echo 블록 제외)이며, 보관된 log 파일(`log-attempt<N>.txt`)의 줄 번호가 아니다.
