# QA 실패 분석 리포트

리포트 형식: `report-1`

## 1. 판정

- run: `9000001`
- 판정: **FAIL**
- 검사 4개: PASS 3 · FAIL 1
- 규칙 버전 `judge-2` · 분류 규칙 `classify-1` · 정책 버전 `academy-3`
- 판정과 검사 상태는 결정적 규칙이 정했다. LLM 분석은 이를 바꾸지 않는다.

## 2. 미실행·불안정

- 미실행·불안정 항목 없음

## 3. 사실 (결정적)

**검사 결과**
- `pytest-unit` (필수): **PASS** · 케이스 1: 통과 1 / 실패 0 / 오류 0 / 건너뜀 0
- `pytest-postgres` (필수): **PASS** · 케이스 2: 통과 2 / 실패 0 / 오류 0 / 건너뜀 0
- `vitest` (필수): **FAIL** · 케이스 2: 통과 1 / 실패 1 / 오류 0 / 건너뜀 0
- `playwright` (필수): **PASS** · 케이스 1: 통과 1 / 실패 0 / 오류 0 / 건너뜀 0

**실패 클러스터 (규칙 분류)**
- C1 `vitest::::src/features/sample/SamplePage.test.tsx::SamplePage > shows the saved value` · 도구 vitest · 발생 1회 · 종류 test
  - 규칙 분류: 없음 (LLM 분석 대상)
  - 사실: 검사 FAIL · 시도 1회차 FAILED · base 없음 · 변경 파일 0개
  - pack 메모: `no_base_commit` (base 커밋이 없어 변경 파일을 조회하지 않았다. 변경 파일 0개는 변경 없음이 아니다), `test_file_unverified` (테스트 파일이 head에 있는지 확인하지 못해 test_key의 파일 구간을 비웠다)

## 4. 원인 후보 (LLM)

아래 내용은 LLM이 제안한 **후보**이며 확인된 사실이 아니다. 형식과 근거 ref 실존만 검사했고, 근거가 가설을 뒷받침하는지는 사람이 확인한다.

### C1
- 대상: `vitest::::src/features/sample/SamplePage.test.tsx::SamplePage > shows the saved value`
- 상태: LLM 분석 **ACCEPTED** — 검증 통과 · 시도 1회
  - 분류 후보: **TO_INVESTIGATE** (후보, 확인되지 않음) · 신뢰도 **LOW** (LLM 자체 평가)
  - 가설 (후보): `E1·E2에 따르면 실제 값은 'saved'였으나 기대값 'draft'와 달라 src/features/sample/SamplePage.test.tsx:12:5의 단언이 실패했습니다. 테스트 이름은 'shows the saved value'인데 기대값이 'draft'여서 기대값 오류일 가능성이 있지만, 테스트 소스와 제품 코드 diff가 없고 changed_files_count가 0이라 제품 결함과 테스트 결함을 구분할 수 없습니다. E3도 실패 사실만 보여 줍니다.`
  - 의심 파일 (후보): `src/features/sample/SamplePage.test.tsx`
  - 근거 ref: [E1](#c1-e1), [E2](#c1-e2), [E3](#c1-e3)
  - 다음 확인 (후보): `src/features/sample/SamplePage.test.tsx 12번째 줄 부근의 단언과 픽스처를 확인해, 'saved' 값을 보여야 하는 테스트가 왜 'draft'를 기대하는지 판단하세요. 이를 위해 SamplePage의 의도된 표시 값 사양과 대조해야 합니다.`
  - 근거 부족: LLM이 근거가 부족하다고 표시했다
  - 근거 목록 (pack)
    - <a id="c1-e1"></a>**E1** · failure_message · `junit:vitest.xml#SamplePage > shows the saved value` ← 후보가 인용
    - <a id="c1-e2"></a>**E2** · stack_excerpt · `junit:vitest.xml#SamplePage > shows the saved value` ← 후보가 인용
    - <a id="c1-e3"></a>**E3** · log_excerpt · `log:Frontend/Run Vitest#L1-L2` (범위의 마지막 줄은 일부일 수 있음) ← 후보가 인용

## 5. 판단 보류·미검증

**판단 보류 (TO_INVESTIGATE)**
- C1 `vitest::::src/features/sample/SamplePage.test.tsx::SamplePage > shows the saved value` — LLM이 근거 부족으로 표시했다

**미검증**
- LLM 후보의 가설과 의심 파일은 실행으로 확인하지 않았다.
- 규칙 분류와 판정은 결정적 규칙의 결과이며, 원인 확인은 별개다.
- `source`의 끝 `...`은 잘림 표식이고 `junit:<파일>#...`은 이름이 빠진 형태다. 줄 범위(`#L<a>-L<b>`)의 마지막 줄은 일부일 수 있다.
- `log:` 근거의 줄 번호는 그 step 출력 기준(명령 echo 블록 제외)이며, 보관된 log 파일(`log-attempt<N>.txt`)의 줄 번호가 아니다.
