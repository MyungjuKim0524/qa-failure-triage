# qa-failure-triage

> CI 테스트 증적을 보존하고 결정적으로 판정하며, 실패 원인 후보를 **근거가 검증된 LLM 분석**으로 제시하는 Evidence-driven QA Agent

**상태: MVP 평가 완료(2026-12-28) · 후속 증적 무결성 검증·PEM 개인키 마스킹·오프라인 run 비교기 추가(2026-12-31)** · Python 3.12 · 로컬 CLI · 1인 개발 공개 프로젝트

## 시연 영상 (62초)
https://github.com/user-attachments/assets/8844e8d9-e331-465e-a7ff-540c0598eb82

합성 실패 run 1건(실제 서비스 데이터 아님)으로 재생 데모 → LLM 없이 분석 → be-myagent v0.2 실시간 호출 1회 → 두 리포트 비교 순서로 보여 준다. 키·주소는 `*`로만 입력했다. 입력 대기는 잘라냈고 응답 대기는 4배속이다(실제 약 9초). 계정 정보가 보이는 화면은 편집에서 뺐다. 출력 예시는 [`examples/demo/`](examples/demo/README.md)에 있다.

## 해결하려는 문제
- 실행되지 않은 검증이 "완료"로 기록된다. E2E job이 skip돼도 CI는 초록색이다.
- 재시도로 통과한 flaky 테스트가 CI 화면에서 사라진다.
- 테스트 파일 이름 변경 등으로 테스트가 수집되지 않아 실행 수가 줄어도 CI는 초록색이다.
- CI 테스트 증적(JUnit artifact)이 보존 기간이 지나면 사라진다.
- 실패 원인을 찾으려면 노이즈가 많은 로그를 반복해서 읽어야 하고, LLM에 로그를 통째로 붙이면 비밀값이 새고 근거 없는 답이 나온다.

근거와 사례: [`docs/planning/IDEA.md`](docs/planning/IDEA.md)

## 설계 원칙
- **Evidence-first**: 판정은 실제 테스트 결과에서만 나온다. 실행되지 않은 필수 검사는 통과가 아니다(`NOT_RUN` → `BLOCKED`). 이전 attempt에서 실패하고 재시도로 통과하면 `UNSTABLE`이다. 증적 파일은 읽을 때마다 `MANIFEST.sha256`과 대조하고, 변조·미등재·링크가 있으면 분석을 멈춘다(exit 1, 리포트 미생성).
- **Deterministic-first**: 파싱, 집계, 판정, 규칙 분류는 코드로 한다. LLM은 규칙으로 분류되지 않은 실패의 **원인 후보만** 제시하며 판정을 바꿀 수 없다(판정 필드가 LLM 출력 계약에 없다).
- **근거 검증**: LLM 답은 스키마, 근거 ref 실존, 의심 파일이 pack 안에 있는지를 통과해야 리포트에 실린다. 통과한 답도 "후보"로 표시한다.

## 구조
```mermaid
flowchart LR
  GH["GitHub Actions run<br/>(읽기 전용 토큰)"] --> C["collect<br/>RawStore: 파일 + sha256, 덮어쓰지 않음<br/>읽을 때마다 해시 재검증"]
  C --> P["parsers<br/>JUnit(pytest·vitest·playwright), step 로그"]
  P --> J["rules: Judge<br/>검사 상태·run 판정 확정"]
  J --> K["rules: Classifier<br/>ENV·FLAKY·NOT_RUN 규칙"]
  J -->|기준 run 지정 시| CMP["rules: Comparator<br/>사라진·새 실패·새 skip 테스트<br/>gate_verdict"]
  CMP --> R
  K -->|규칙으로 분류됨| R["report<br/>Markdown 리포트"]
  K -->|미분류 클러스터만| E["evidence: PackBuilder<br/>허용 필드·크기 상한"]
  E --> G1["① 입력 가드레일<br/>마스킹·잔여 탐지 시 차단"]
  G1 -->|정제된 pack만| L["LLM<br/>be-myagent 릴리즈"]
  L --> G2["② 출력 가드레일<br/>스키마·근거 실존·재검사"]
  G2 -->|원인 후보| R
  J -. 판정은 이후 단계에서 바뀌지 않음 .-> R
```

처리 순서는 `collect → parse → judge(판정 확정) → classify → (미분류만) pack → sanitize → LLM → validate → report`다. 기준 run을 지정하면 judge 뒤에 `compare`가 Judge 판정과 별개인 `comparison_verdict`·`gate_verdict`를 낸다. 자세한 설계는 [ARCHITECTURE](docs/engineering/ARCHITECTURE.md)에 있다.

## 가드레일 4계층
| 계층 | 막는 것 | 방법 |
|---|---|---|
| ① 입력 | 개인정보·비밀값 유출, 과도한 전송 | 허용 필드만 담는 Evidence Pack, 크기 상한, 마스킹(이메일·전화·토큰·키·PEM 개인키·사용자 경로 등), 마스킹 뒤 잔여 탐지 시 전송 차단, 전송 감사 로그 |
| ② 출력 | 환각, 형식 위반, 응답 속 개인정보 | JSON 스키마, 근거 ref 실존, 값 집합, 출력 재검사. 통과하지 못하면 원인 후보 없이 `TO_INVESTIGATE` |
| ③ 행동 | LLM이 판정을 바꾸거나 명령 실행 | 출력 계약에 판정 필드 없음, 도구 없음, 판정 뒤 쓰기 경로 없음 |
| ④ 운영 | 키 유출, 과다 호출 | 키는 환경변수로만, 로그 마스킹, 호출 대상 1개·만료 있는 키, 실행당 호출 상한, 평가 시간에만 배포 |

가드레일 코드는 변경마다 L3 독립 검수(새 세션)를 거쳤다. 정규식·블록 탐지의 알려진 한계는 [DECISIONS](docs/records/DECISIONS.md) DEC-031·032·036·052에 공개했다.

## 결과 (test split 24건, 2026-12-27)
SUT 1개(오너 소유 웹 서비스)의 CI에서 **결함 주입 18건 + 실제 실패 6건**을 평가했다. 라벨은 실행 전에 동결했고, 다른 계열 에이전트 2개가 블라인드로 교차 검토했다. 주입 결함의 1/3은 분석기 정보를 받지 않은 다른 계열 에이전트가 설계했다.

| 조건 | 설명 | macro-F1 | 정확도 | 기권률 | 원인 파일 hit@1 | False PASS |
|---|---|---|---|---|---|---|
| B-CI | CI 결과 그대로 | – | – | – | – | **4** |
| B1 | 규칙만(LLM 없음) | 0.45 | 0.29 | 0.71 | – | 0 |
| B2 | 같은 LLM + 원본 실패 로그 끝부분 | 0.61 | 0.43 | 0.57 | 0.10 | 0 |
| **B3** | **QA Agent 전체**(규칙 + Evidence Pack + LLM + 가드레일) | **0.72** | **0.71** | 0.08 | **0.92** | **0** |

- B2·B3은 3회 반복 평균이다. 두 조건의 실제 호출 165회가 모두 출력 가드레일을 통과했고(근거 유효율 1.00), B3은 3회 답이 모두 같았다(일관성 1.00). 호출 지연 중앙값 7.7초
- 측정 환경: 로컬 1대, be-myagent 릴리즈 v0.2, 모델 `claude-opus-5-5`, 프롬프트 `triage-v1`, 2026-12-27

### 불리한 결과
- **실제 실패 6건에서는 B3이 1건만 맞혔다**(정확도 1/6, 규칙만 쓴 B1과 같다). 주입 결함 18건의 성능(정확도 0.89)이 실제 실패 성능을 대신하지 않는다.
- test 24건 중 B3이 잘못 분류한 5건(주입 2, 실제 3)은 3회 모두 같은 답이었다. 반복으로 잡히지 않는 체계적 오류다. 실제 실패의 나머지 2건은 근거 부족으로 기권했다.
  - 미실행(NOT_RUN)을 그 원인의 분류(TEST·ENV)로 답함 2건
  - 날짜에 기대는 테스트 결함을 FLAKY로 답함 2건(원인 파일은 맞힘)
  - 정답 원인 파일이 그 run의 변경 파일이 아니라 pack에 없었음 1건
- dev split에서는 테스트 파일 이름 변경으로 테스트 13개가 수집되지 않은 run을 **PASS로 판정**했다(False PASS 1). 기준 run과 비교해야 드러나는데 당시 평가 범위에서는 뺐다(이후 오프라인 비교기를 추가했고, 같은 결함을 다시 실행한 실제 run에서 `gate BLOCKED`로 잡히는 것을 확인했다. 아래 "기준 run 비교" 참조).
- 오너가 같은 6건을 GitHub 화면만 보고 분류한 결과(B0)도 4/6으로 B3과 같았고, 분석 시간 차이는 측정 오차 안이었다(참고치: 측정자가 정답을 안다). 규칙으로 분류된 리포트 3건은 "근거가 부실해 납득되지 않는다"는 평가를 받았다.

### v1.1 규칙 시뮬레이션 (독립 평가 아님)
위 오류 두 가지를 막는 규칙을 **결과를 본 뒤 만들어 저장된 출력에 적용**하면 B3 macro-F1이 0.72 → 0.89가 된다. 코드에 넣지 않았고, test 오답에 맞춘 규칙이라 낙관 편향이 있다. 성능 주장에 쓰지 않는다. 실제 실패 정확도는 그대로(1/6)다.

### 한계
- 단일 SUT, 단일 모델(다른 후보 릴리즈가 플랫폼 검수에서 반려되어 모델 비교 없음, AC-050 BLOCKED(외부)), test 24건. 신뢰구간 없이 n을 적고 일반화하지 않는다.
- 프롬프트 튜닝 0회(튜닝 전 성능). 평가 계획은 라벨 동결 뒤, 첫 실제 LLM 실행 전에 동결했다.
- **미구현(범위 축소)**: 읽기 전용 API(AC-029), 웹 화면(AC-030), run 단위 삭제 명령(AC-038). 화면 대신 Markdown 리포트를 낸다. (run 간 비교 AC-016~018은 2026-12-27 MVP 평가 이후 오프라인 순수 비교기·CLI로 추가했다, [DEC-051](docs/records/DECISIONS.md).)
- 비교기는 기준 run을 명시 지정해야 하고(자동 선택 없음, BL-039), 의도한 테스트 삭제도 `DISAPPEARED`로 본다(허용 목록 없음, BL-040).
- 토큰 사용량과 리포트 주장 정확도는 측정하지 않았다.
- 평가 입력인 원본 CI 로그는 공개하지 않았고 GitHub artifact도 만료되어, 외부에서 수치를 처음부터 다시 계산할 수는 없다. 코드·라벨·split·주입 카탈로그·출력 해시는 공개했다.

전체 표(클래스별·케이스별·설계자별), 오류 분석, 계획과 달라진 점: **[결과 문서](docs/records/RESULTS.md)**. 측정 원본: [VERIFICATION](docs/records/VERIFICATION.md) MEAS-003·004·005, SIM-001(비교기 실데이터 확인은 MEAS-007).

## 실행 방법
Windows 11 + PowerShell 기준이다(CI는 Ubuntu에서 같은 테스트를 돌린다).

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\ruff.exe check .
.venv\Scripts\python.exe -m pytest -q          # PostgreSQL 통합 테스트는 QA_DATABASE_URL이 없으면 skip
```

**run 수집과 분석(LLM 없음)**: GitHub Actions run 하나를 로컬에 보존하고 판정·리포트를 만든다. 수집에는 읽기 전용 GitHub 토큰(fine-grained: Actions read, Contents read, Metadata)이 필요하다. 분석 단계는 네트워크를 쓰지 않는다.
```powershell
$env:QA_GITHUB_TOKEN = "<읽기 전용 토큰>"
.venv\Scripts\qa-agent.exe collect --repo <OWNER/NAME> --run-id <run id> --root $env:TEMP\qa-raw
.venv\Scripts\qa-agent.exe analyze --run-dir $env:TEMP\qa-raw\runs\<run id> --out $env:TEMP\qa-out
```
예: 보관본의 run 50027729111은 CI가 success였지만 `verdict UNSTABLE`로 나온다(attempt 1에서 실패한 테스트가 attempt 2에서 통과). `report.md`의 섹션은 판정 → 미실행·불안정 → 결정적 사실 → LLM 원인 후보 → 판단 보류·미검증 순서다. 출력 폴더는 매번 새로 지정한다(덮어쓰지 않음).

- 분석은 읽는 파일마다 `MANIFEST.sha256`의 해시를 확인한다. 변조·미등재 파일이나 경로 중간의 링크(junction·symlink)가 있으면 `evidence integrity failed: <파일>`로 exit 1이 되고 `report.md`를 만들지 않는다. `summary.json`의 `input_digest`는 이번 판정에 실제로 읽은 파일들의 해시 묶음이다.
- GitHub artifact는 보존 기간이 지나면 사라진다. 이 run의 JUnit artifact도 이미 GitHub에서 만료되어, 지금은 보관본으로만 다시 분석할 수 있다.
- 보관본(`evidence-archive/`, 원본 CI 로그)과 평가 원시 출력(`data/`)은 공개 저장소에 올리지 않는다. 평가 결과의 해시는 [결과 문서](docs/records/RESULTS.md)에 있다.

**기준 run 비교(오프라인, AC-016~018)**: 두 run 폴더의 JUnit 결과를 비교해 신규 실패(`NEW_FAILURE`), 사라진 테스트(`DISAPPEARED`), 새 skip(`NEW_SKIP`) 등을 찾는다. Judge `verdict`는 바꾸지 않고(DEC-001) 별도 `comparison_verdict`와 합산 `gate_verdict`를 낸다. 기준 run은 명시 지정만 지원하며, 기준 run 판정이 `PASS`이고 같은 저장소·정책·시간 순서(`base < target`)일 때만 비교한다(아니면 `INCOMPARABLE`). 두 run 모두 읽기 시 `MANIFEST.sha256` 무결성 검증을 거친다.
```powershell
# 단독 비교: comparison.json · comparison.md 생성
.venv\Scripts\qa-agent.exe compare --base-dir $env:TEMP\qa-raw\runs\<base run id> --target-dir $env:TEMP\qa-raw\runs\<target run id> --out $env:TEMP\qa-compare

# 분석 + 기준 run 비교: report.md 상단("기준 run 비교" 블록) · summary.json(gate_verdict) · comparison.json 생성
.venv\Scripts\qa-agent.exe analyze --run-dir $env:TEMP\qa-raw\runs\<target run id> --compare-base $env:TEMP\qa-raw\runs\<base run id> --out $env:TEMP\qa-out
```
예: 보관본에서 base `50027604484` → target `50028571454`를 비교하면 `comparison REGRESSION`, Vitest `NEW_FAILURE` 1건(`MessageOperationsPage > opens the class being worked on in another screen`), `gate FAIL`(Judge `FAIL` 유지)이 나온다. 필수 검사에서 `NEW_FAILURE`·`DISAPPEARED`·`NEW_SKIP`이 1건 이상이면 Judge `PASS`/`UNSTABLE`도 `gate_verdict`는 `BLOCKED`가 된다. `--compare-base`를 생략하면 기존 `report.md`·`summary.json` 출력과 바이트 단위로 같다.

실데이터 예(MEAS-007): lab 저장소에서 테스트 모듈 이름을 바꿔 PostgreSQL 테스트 13개가 수집되지 않는 결함(INJ-N03)을 다시 실행한 run은 CI success, Judge `PASS`다. 같은 날 실행한 기준 run과 비교하면 `pytest-postgres`(필수) 141 → 128, `DISAPPEARED` 13건으로 `comparison REGRESSION`·`gate BLOCKED`가 나온다(LLM 호출 없음).

## 재생 데모 (REPLAY, 실시간 호출 아님)
API 키와 네트워크 없이 LLM 단계를 재현한다. `examples/replay/`에는 **합성 pack**에 대해 2026-12-22에 실제로 받은 응답이 녹화되어 있다(릴리즈 v0.2, `claude-opus-5-5`, `triage-v1`).

```powershell
.venv\Scripts\qa-agent.exe llm call --provider replay --pack tests\fixtures\packs\pack-01-product-defect.json --out $env:TEMP\replay-demo
# REPLAY(녹화 응답): recorded answer, not a live call
# pack-01-product-defect  REPLAY  HTTP 200  ACCEPTED ...
```
- pack은 실시간 호출과 똑같이 정제·직렬화되고, 녹화는 전송 payload의 SHA-256으로 찾는다. 답은 출력 가드레일을 다시 통과한다. 결과 JSON에 `"mode": "REPLAY"`, `"label": "REPLAY(녹화 응답)"`이 찍힌다. 결과의 `recorded_at`은 재생한 시각이고, 녹화 시각은 `examples/replay/recordings/*.json`에 있다.
- 녹화에 없는 pack은 네트워크 없이 `REPLAY_NOT_RECORDED`로 끝난다.
- **재생 결과는 녹화된 답이지 현재 LLM 성능의 증거가 아니다.** 성능은 위 결과표(실시간 측정)만 본다. 녹화본 상세: [`examples/replay/README.md`](examples/replay/README.md)

**실시간 호출 예시**: [`examples/demo/`](examples/demo/README.md)에 합성 실패 run 하나를 LLM 없이 분석한 리포트와 실시간 호출(2026-12-28, v0.2)로 분석한 리포트를 함께 두었다. 두 리포트의 판정·사실 절은 글자까지 같고, 근거가 부족한 run에서 모델은 원인을 짚으면서도 `TO_INVESTIGATE`로 기권했다.

**실시간 호출**은 be-myagent 릴리즈 배포와 API 키(환경변수)가 필요하다. 절차와 안전 조건은 [DEPLOYMENT](docs/engineering/DEPLOYMENT.md)에 있다. 실제 실패 데이터(GT-REAL)는 기본으로 실시간 분석이 막혀 있다. 평가 실행에서만 test split 확인 문구(`--confirm-test-split`)로 명시 허용했고, 그때도 입력 가드레일을 통과한 pack만 보냈다.

## 비교: gstack
[gstack](https://github.com/garrytan/gstack)은 코딩 에이전트용 프롬프트 스킬 모음이다. 비교 기준 커밋은 `0e90804`(2026-12-27, main)다.

| 항목 | gstack (`0e90804`) | 이 프로젝트 |
|---|---|---|
| 형태 | Claude Code 등에 설치하는 스킬(SKILL.md) | 독립 Python CLI |
| 관련 스킬 | `/health`: typecheck·lint·test·dead-code를 0~10 가중 점수로. `/ci-audit`: Actions 속도·비용 감사. `/qa`는 README 기준 "삭제됨" | CI 증적 보존, 결정적 판정(NOT_RUN·UNSTABLE), 실패 원인 후보 |
| 판정 주체 | 에이전트(LLM)가 지시문대로 수행 | 코드 규칙. LLM은 판정 불가 |
| 차용한 개념 | 실행마다 새 디렉터리(덮어쓰지 않음), baseline 비교, report-only 기본, 수정·재시도 상한, 평가 라벨 사전 등록, 불리한 결과 공개 | |
| 차용하지 않은 것 | 가중 점수(가중치 근거를 방어하기 어렵다), 설치·의존(전역 훅) | |

형태·관련 스킬·판정 주체는 위 커밋의 README와 SKILL.md 머리말을 GET으로 읽고 적었다. 차용한 개념은 설계 초기 조사(DEC-003, 커밋 미고정)에서 가져왔고, 그중 report-only 모드의 출처였던 `/qa-only`는 이 커밋에서 삭제됐다. 기능 비교 실험은 하지 않았다(DEC-003).

## 문서
| 문서 | 내용 |
|---|---|
| [결과 문서](docs/records/RESULTS.md) | 평가 결과 전체, 오류 분석, 한계 |
| [현재 상태](docs/CURRENT_STATE.md) | 진행 단계와 다음 작업 |
| [기획서](docs/planning/PROPOSAL.md) · [요구사항](docs/planning/PRD.md) | 기능, 범위, 완료 조건(AC) |
| [평가 계획](docs/planning/EVALUATION_PLAN.md) | 실행 전에 동결한 실험 설계와 지표(v1.0) |
| [기술 설계](docs/engineering/ARCHITECTURE.md) | 구성 요소, LLM 연동 계약, 데이터 모델, 보안 설계 |
| [의사결정 기록](docs/records/DECISIONS.md) · [검증 기록](docs/records/VERIFICATION.md) | 결정·기각 사유, 독립 검수와 측정 원본 |
| [작업 계획](docs/engineering/TASKS.md) | 단계별 작업, 후속 수정, 백로그 |

## 개발 방식
[VibeCoding Development Standard v1.3.1](AGENTS.md) 기반의 문서 주도 개발이다. AI 코딩 에이전트가 작업 단위(Task)별로 구현하고, 가드레일·평가처럼 위험한 변경은 새 세션의 독립 검수를 통과해야 병합했다. 측정하지 않은 수치는 성과로 기재하지 않는다.
