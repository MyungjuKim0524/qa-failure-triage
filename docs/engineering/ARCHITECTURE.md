# 기술 설계 — Evidence-driven QA Agent (`qa-failure-triage`)

상태: APPROVED (2026-12-21, 아키텍처 D안) | 버전: 0.1 | 담당: 프로젝트 오너 / 승인: 프로젝트 오너

## 요구사항·제약 / 시스템 경계
- **요구**: `PRD.md` REQ-001~012, PRIV-001~005, SEC-001~006, NFR-001~005
- **제약**: 1인 개발, Windows + D 드라이브, 무료·저비용, SUT 읽기 전용, LLM은 be-myagent만 사용(12/31까지 무료)
- **시스템 경계**
  - 안쪽: QA Agent 프로세스(CLI, 로컬 API, 웹), 로컬 원본 저장소, 로컬 PostgreSQL
  - 바깥: GitHub REST API(입력, 비신뢰), be-myagent 릴리즈 `qa-failure-triage`(출력 대상, 응답은 비신뢰)

## 구성요소·책임·의존 방향 / 데이터 흐름

```text
 GitHub Actions (SUT / lab fork)                         be-myagent  qa-failure-triage
        │  REST (read-only token)                              ▲  POST /agent/v1/run (x-api-key)
        ▼                                                      │  정제된 Evidence Pack만
┌──────────────────────────── QA Agent (로컬) ─────────────────┼──────────────────────────┐
│ collect/  GitHubClient ─► Collector ─► RawStore (파일 + sha256 매니페스트, 불변)        │
│ parsers/  SafeXml ─► JUnit 어댑터(pytest · vitest · playwright) ─► 정규화 모델           │
│ rules/    Policy(TOML) ─► Judge(검사 상태·run 판정) ─► Classifier(flaky·env·not-run)    │
│           Comparator(run 간 비교)                                                        │
│ evidence/ PackBuilder ─► guardrails/Sanitizer [가드레일 ① 입력] ─► llm/Provider ────────┘
│                          guardrails/Validator [가드레일 ② 출력] ◄── 응답(비신뢰)
│ report/   Markdown 리포트          store/  PostgreSQL (SQLAlchemy, Alembic)
│ api/ web/ FastAPI 읽기 전용 + Jinja2 화면 (127.0.0.1)     eval/  실험 실행기·채점기
│ cli.py    모든 쓰기 작업의 진입점
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

**의존 방향**: `domain`(순수 모델·enum, I/O 없음) ← `rules`, `guardrails`, `evidence`, `report`(순수 로직) ← 어댑터(`collect`, `parsers`, `llm`, `store`, `api`, `web`, `cli`). 순수 로직은 네트워크·DB 없이 단위 테스트한다(NFR-004). `report`는 `domain`·`rules`만 import하고 LLM 결과는 Protocol(`ClusterAnalysisLike`)로 받는다(T-111). 기록된 예외: `rules/judge.py` → `qa_agent.parsers`(바이트 파서). `tests/unit/rules/test_rules_imports.py`가 judge.py 한정으로 고정한다. rules는 llm·guardrails·collect·evidence·report·eval·store·api·web·cli를 import하지 않는다(DEC-038 E, BL-014 닫음).

**6개 역할과 모듈의 대응** (에이전트 6개를 따로 두지 않음, DEC-001)
| 역할 | 구현 | LLM 사용 |
|---|---|---|
| Planner | (P1) 변경 파일 기반 영향 분석 규칙 | 아니오 |
| Executor | GitHub Actions 그대로 (P1: 승인 기반 `workflow_dispatch`, T-405: 실패 시 분석 워크플로 자동 실행) | 아니오 |
| Observer | Collector + RawStore + Parsers | 아니오 |
| Evaluator | Judge + Classifier(규칙) → 미분류 클러스터만 LLM | **일부** |
| Verifier | (P1) 재실행 결과로 flaky·재현 확인 | 아니오 |
| Reporter | Markdown 템플릿 + LLM 원인 후보(검증 통과분) | 일부 |

**처리 순서(run 1개)**
1. `collect`
2. `parse`
3. `judge`: 판정 확정. **이후 어떤 단계도 판정을 바꿀 수 없다.**
4. `classify`
5. 미분류 클러스터마다 `pack → sanitize → (차단 또는 전송) → validate`
6. `report`
7. `store`

## 소스 구조 (계획)
```text
src/qa_agent/
  domain/      models.py (CheckResult=규약 v1, TestCaseResult, RunVerdict, Category, enums), comparison.py (T-303·DEC-051: frozen 비교 모델 — CaseChangeKind, ComparisonVerdict, RunRef, CaseChange, CheckComparison, RunComparison, GateDecision)
  parsers/     safe_xml.py, junit_pytest.py, junit_vitest.py, junit_playwright.py
  collect/     github_client.py, collector.py, raw_store.py(읽기 규칙, FU-016·DEC-050: `read_bytes`는 MANIFEST 포함 여부와 단일 읽기 바이트의 SHA-256을 항상 검증하고(옵션 없음, 실패 닫힘, 미등재 `RawStoreError`·불일치 `TamperedFileError`), `_path`는 `root.resolve() / rel == path.resolve()` 비교로 경로 중간·끝의 symlink·junction을 거부한다. `exists`는 존재 확인만 유지. 검증 통과 읽기는 인스턴스별로 기록해 `analyze` `input_digest` 계산에 쓴다. 한계: MANIFEST 자체를 파일과 함께 재작성한 변조는 탐지 불가)
  rules/       policy.py, judge.py(판정 + T-303 읽기 전용 `used_check_cases` 공개, 판정 불변), classify.py, compare.py(T-303·DEC-051: 순수 run 비교기 `compare-1`, I/O·파서 직접 import 없음, `RunVerdict` 미변경, `comparison_verdict`·`gate_verdict` 산출), normalize.py
  guardrails/  detectors.py, sanitizer.py, validator.py
  evidence/    pack_builder.py, run_loader.py, step_logs.py(합본 CI 로그를 job·step별 출력으로 나눔, 명령 echo 블록 제외)
  llm/         provider.py(Protocol), fake.py, bemyagent.py, flow/triage-v1.md(프롬프트 원본)
  report/      markdown.py(render_report, AC-026 섹션 순서 + 선택 `comparison` 상단 "기준 run 비교" 블록(AC-017, 미지정 시 바이트 동일)·`render_comparison`, DEC-051), text.py(비신뢰 문자열 표시 code()·visible(), DEC-035). 템플릿 미사용. `log:` 근거의 `#L<a>-L<b>`는 그 step 출력 기준(명령 echo 블록 제외)이며 보관된 `log-attempt<N>.txt` 줄 번호가 아니다(DEC-038 F). `report/cli.py` — `qa-agent analyze`([--compare-base]: 기준 run은 별도 `RawStore` 인스턴스로 읽으며 target `summary.json`의 `input_digest`는 target store 전용으로 유지하고, `--compare-base` 지정 시에만 `compare_base_input_digest`·`compare_base_run_id`·`comparison_verdict`·`gate_verdict`·`comparison.json`을 추가한다, DEC-051) 및 `qa-agent compare`(--base-dir, --target-dir, --out → `comparison.json`·`comparison.md`) 어댑터. step 로그는 최신 attempt의 합본 로그 `log-attempt<N>.txt`(보관본)를 먼저 읽는다. 없으면(수집 run) MANIFEST에 있는 `logs/attempt-<N>/<job 폴더>/<번호>_*.txt`를 색인 step 번호로 매칭해 읽는다. job 폴더는 색인 job 이름에 collector의 `safe_relpath(sanitize=True)`를 적용한 이름이고, `/`·`\`·`..`가 든 job 이름은 읽지 않는다. 같은 번호가 둘이면 이름순 첫째를 읽는다. 두 형식 모두 `evidence.step_logs`의 같은 규칙(타임스탬프·BOM·ANSI 제거, `##[group]Run` echo 블록 제외, step당 echo 제외 출력의 앞 400줄과 뒤 400줄(800줄 이하면 전부)·줄당 400자, 남긴 줄마다 원래 번호(1부터, `StepLines.numbers`), FU-013·DEC-044)을 쓴다. 매칭되는 step 파일이 하나도 없을 때만 `step_logs_unavailable`이다. pack 로그 창의 `#L`은 원래 번호이고, 창은 앞·뒤 구간 하나 안에서만 잡는다(끊긴 곳을 넘지 않는다). STEP 클러스터 창은 실제 끝 30줄이다. 한계: 800줄이 넘는 step의 가운데 줄(401번째부터 끝에서 401번째까지)은 규칙과 pack에 들어가지 않는다. TEST 창은 남긴 줄 중 첫 일치 기준이라 이름이 앞 구간에도 나오면 앞 창을 고른다. B2(`eval/runs.py`)는 원본 로그 끝부분을 그대로 쓴다(DEC-044). 색인 job 이름 둘이 같은 폴더로 바뀌면(`a:b`·`a_b`) 같은 파일을 읽는다(이 SUT의 job은 Backend·E2E·Frontend라 해당 없음, REV-034 N-3). (FU-012) run 폴더(백업은 MANIFEST 검증 뒤 `--out` 아래 임시 store) → judge → classify → PackBuilder(`llm_targets`만) → TriageAnalyzer(`guarded_send`) → `render_report`. 출력은 `report.md`·`summary.json`(`input_digest`: 이번 판정에 실제로 검증해 읽은 store 파일 `<sha256> *<rel>` 정렬 줄들의 SHA-256, FU-016·DEC-050)·`logs/pack-build.jsonl`(LLM 모드면 `transmission-audit.jsonl`·`analysis.jsonl`도). RawStore 무결성 오류(`TamperedFileError`·미등재·링크 거부)는 `AnalyzeError("evidence integrity failed: <rel>")`로 exit 1 중단하며 `report.md`를 쓰지 않는다(DEC-050 D1=(a)). `--out`은 새 폴더나 빈 폴더만 받는다. 한 폴더에는 한 run·한 모드만 담고, 쓴 폴더는 지우지 않고 거부한다(AC-037). run 폴더의 root와 그 안, Git 작업 트리(`data/` 제외), `evidence-archive/`는 쓰지 않는다. 사용 오류는 폴더를 만들기 전에 exit 2다. 리포트 순수 모듈은 `__init__`·`markdown`·`text`이고 어댑터를 import하지 않는다(정적 검사 + 하위 프로세스 `sys.modules` 검사). (DEC-039) `--llm bemyagent`는 run 폴더 `ROLE.txt`(64바이트 이하 ASCII, 앞뒤 공백·탭·CR·LF만 무시)가 PROBE·BASE_BEFORE·BASE_AFTER·BASE_LATEST·SYNTHETIC일 때만 보낸다. SYNTHETIC은 합성 테스트 데이터 전용이며 실제 보관본에는 없다. FAIL·RERUN(GT-REAL, test split)과 ROLE 없음·읽을 수 없음·알 수 없음은 키 검사·provider 설정 읽기·폴더 생성 전에 exit 2다(실패 닫힘, DEC-038 G). 수집 run(`collection.json`)도 ROLE이 없으면 거부한다. 평가 하네스(T-207b)만 `analyze_run(allow_gt_real=True)`로 연다. bool `True`만 열고, CLI 옵션·환경변수로는 열 수 없다. `analyze_run`은 mode와 provider가 맞지 않으면 출력 폴더 검사 전에 사용 오류다(`none`에 provider, `fake`에 FakeProvider·하위 클래스가 아닌 provider). 리포트를 다 쓴 뒤 요약 줄 출력 실패는 exit 0을 바꾸지 않는다(경고 1줄, stdout이 없으면 줄을 건너뜀). (FU-011, REV-027·029)
  store/       db.py(QA_DATABASE_URL·redact_url·make_engine, URL 원문 검사로 userinfo 밖 자격증명 거부), tables.py(모델·명명 규칙·CHECK·JSONB_NULLABLE), repository.py(T-302: run 하나 = 트랜잭션 하나, (A′) 상위 upsert·자식 삭제 후 재삽입, Judge 출력만으로 run_verdict·check_result), rebuild.py·cli.py(`qa-agent db rebuild --store|--backup [--run] [--analysis-log] [--discard-analysis]`, LLM 없음)   (Phase 3)
  api/ web/    app.py, templates/                     (Phase 3~4)
  eval/        dataset.py(동결 기록·해시), scorer.py(schema 4: DEC-041 `not_sent`, DEC-043 4 규칙 처리 비율에서 RULE·TO_INVESTIGATE 제외), runner.py(`qa-agent eval run`: split 게이트 → 출력·정제 설정 검사 → change source(GitHub 읽기 전용) → provider → 실행 하나에 `CallLimiter` 하나(B2·B3 공유) → B-CI·B1 1회, B2·B3 ×n. 출력 run.json·predictions.jsonl·calls.jsonl·raw/. NO_BASE_DIFF가 LLM 경로의 1/3을 넘으면 경고), runs.py(run_ref, 수집 run step 로그, ROLE은 파일이 없을 때만 "없음"), b2.py, changes.py(DEC-038 A: push는 같은 저장소·같은 브랜치의 직전 성공 push run head, PR은 head 브랜치 PR 목록에서 head가 같은 PR → 조상인 PR 순으로 정확히 하나를 고르고 그 base와의 merge-base. 정하지 못하면 NO_BASE_DIFF). `--llm bemyagent`는 동결 기록이 필요하다. 통과한 run에만 `analyze_run(allow_gt_real=True, limiter=…)`를 넘긴다. (T-207b, REV-033·036)
  cli.py
alembic/       env.py(URL은 database_url()로만), versions/0001_initial_schema.py   / alembic.ini(URL 없음) / docker-compose.yml(PG 17, 127.0.0.1:55441, named volume qa-agent-pg)
config/        policy.academy.toml, sanitizer.toml   (stdlib tomllib, 추가 의존성 없음)
               정책 검사별 선택 키 `test_step`, `non_environment_steps`(분류 전용, 판정 영향 없음, DEC-027)
tests/         unit/, golden/, fixtures/(백업에서 잘라낸 최소 파일)
```

## 기술·버전 / 선정 근거 / 대안
| 영역 | 선택 | 근거 | 대안과 기각 사유 |
|---|---|---|---|
| 언어 | Python 3.12 (로컬 3.12.10 확인) | SUT와 같은 스택이라 학습 비용 0, 운영·디버깅 경험 재사용 | Node: SUT 백엔드와 달라짐 |
| 모델·검증 | Pydantic v2 | 규약 v1 모델과 LLM 출력 검증을 같은 도구로 | dataclass + 수동 검증: 코드 증가 |
| XML | **defusedxml** (승인됨) | 외부 XML은 비신뢰 입력. XXE와 엔티티 폭탄 방어(AC-007) | stdlib ElementTree: 방어 불충분 |
| HTTP | httpx (+ 내장 MockTransport) | GitHub와 be-myagent 모두. 모킹 라이브러리 추가 불필요 | requests: 테스트 모킹에 별도 라이브러리 필요 |
| 설정 | TOML + stdlib `tomllib` | 의존성 0 | YAML: 의존성 추가 |
| CLI | stdlib `argparse` | 의존성 0 | Typer: 편하지만 필수 아님 |
| DB | PostgreSQL 17 (Docker, D 드라이브 볼륨) + SQLAlchemy 2 + Alembic + psycopg 3 | 유니크 제약으로 멱등 적재, JSONB, SUT와 같은 스택 | SQLite: MVP는 가능하나 SUT 경험을 살리기 어렵고 동시 접근에 약함 (DEC-008) |
| API·화면 | FastAPI + Jinja2 서버 렌더 | OpenAPI 자동 생성, 화면 3개에 SPA 불필요 (DEC-009) | React: P1 |
| 테스트·품질 | pytest, ruff | SUT와 같음 | — |
| LLM | be-myagent 릴리즈 + 직접 만든 `LLMProvider`(구현: BeMyAgent, Fake(테스트), Replay(녹화 응답 재생, 네트워크 없음, DEC-018)) | 프로젝트 제약. 단일 구조화 호출이라 프레임워크 불필요 (DEC-002, DEC-005) | LangChain·LangGraph: 기각 |

정확한 버전 고정은 FOUNDATION B(T-002)에서 실제 설치 결과로 기록한다.

## LLM 연동 계약 (be-myagent `qa-failure-triage`)
**플로우(최소 구성, 도구 카드 없음 — SEC-004)**: 채팅 입력 → 구조화 출력(모델: 운영자 제공 모델 중 선택, 형식 지시문 = `llm/flow/triage-v1.md`) → 파서(Stringify) → 채팅 출력

- **프롬프트 원본은 Git**(`llm/flow/triage-vN.md`)에 두고 플로우에 복사한다. 릴리즈 버전과 프롬프트 버전 대응표는 `DEPLOYMENT.md`에서 관리한다.
- **호출**: `POST <릴리즈 주소>/agent/v1/run`, 헤더 `x-api-key`, 본문 `{"input_value": <Evidence Pack JSON 문자열>, "input_type": "chat", "output_type": "chat"}`
  - `session_id`는 보내지 않는다(T-108 실측, VERIFICATION MEAS-001). 보내면 세션이 재사용되어 이전 pack이 문맥에 남을 수 있다. 평가는 pack별 독립 호출이어야 재현성을 말할 수 있다. 세션 한도 문제는 실측에서 나타나지 않았다. T-208 배치에서 제한 응답이 처음 나오면 다시 정한다.
  - 응답 최상위 키: `outputs`, `session_id`, `guardrail`(T-108 실측).
  - 응답 텍스트 위치(정본): `outputs[0].outputs[0].results.message.text`. 같은 답이 다른 경로에도 있으나 일부는 줄바꿈이 바뀌어 있어 쓰지 않는다.
  - 텍스트는 코드 펜스(```` ```json … ``` ````) 하나로 전체가 감싸져 온다(파서 Stringify, 실측 7/7). **텍스트 전체가 펜스 하나일 때만** 벗긴다. 본문 중간에서 JSON을 찾아내지 않는다.
  - `guardrail`은 플랫폼 자체 입력·출력 검사 결과다. `guardrail.blocked`가 true이면 답으로 쓰지 않는다(`PROVIDER_INVALID`, 재시도 없음). 플랫폼 검사는 이 프로젝트의 가드레일을 대체하지 않는다.
  - `guardrail`이 없으면 기존대로 답 경로를 본다(플랫폼 검사는 보조 신호이고 답은 항상 출력 가드레일을 거친다). `guardrail`이 있는데 객체가 아니거나 `blocked`가 bool이 아니면 `PROVIDER_INVALID`(`GUARDRAIL_UNREADABLE`, 2xx 비정상 본문처럼 1회 재시도)다. 기록에는 상태 코드 요약만 남긴다(id·checksum·모델명 제외). `blocked=false`인데 `action`이 `allow`가 아닌 경우는 측정 전이라 기록만 한다(BL-030).
  - 본문은 위 3필드뿐이다. payload가 정확히 `str`이 아니면 보내지 않는다(`PAYLOAD_NOT_STR`, INC-001).
  - 응답 진단: content-type·server 헤더(허용 문자 100자, 아니면 `?`), 본문 크기, 4xx 오류 본문(16KB까지)의 짧은 오류 코드만 남긴다. 본문 내용은 남기지 않는다.
  - 재생(DEC-018): `ReplayProvider`는 guarded_send가 보내는 payload의 SHA-256(= 감사 `pack_sha256` = 분석 `input_hash`)으로 녹화본을 찾는다. 녹화본 형식은 `qa-agent-replay/1`(정본 텍스트 + 메타데이터, `examples/replay/`)이다. pack 직렬화·Sanitizer·출력 계약이 바뀌면 다시 녹화한다. 녹화에 없는 pack은 `REPLAY_NOT_RECORDED`(PROVIDER_ERROR, 네트워크 없음)다.
  - 실제 호출 CLI(`qa-agent llm call`, 결과 `qa-agent-llm-call/1`)는 원문 `text`를 출력 가드레일이 검사한 `output`과 같은 내용일 때만 남긴다. 기준은 펜스 하나 제거(Validator와 같은 규칙), 모든 깊이의 중복 키 거부, 파싱 결과가 `output`과 같음이다. 아니면 `text=null`과 `text_dropped`(`NOT_ACCEPTED`·`OUTPUT_MASKED`·`NOT_CANONICAL`)를 남긴다. 결과와 이번 실행이 덧붙인 로그 줄은 두 가지를 검사한다. 키·URL·host·사용자 폴더·계정·PC 이름은 직렬화 텍스트에서 원문·JSON 이스케이프로, 대소문자 무시로 본다. 로컬 경로 모양(드라이브·UNC·사용자 폴더)은 디코드된 문자열 키·값에서 본다. 로그는 줄마다 디코드하고, JSON이 아닌 줄은 원문으로 본다. 걸리면 결과를 쓰지 않고 exit 3이다. 고정 검사 이름(`secret-key`·`secret-url`·`secret-host`·`secret-env-<변수>`·`local-path-drive`·`local-path-unc`·`local-path-user`, 값 없음)과 로그 파일 이름, 공유 금지 안내만 출력한다. 로그는 지우지 않는다(AC-037). `--out`은 저장소 루트(`.git` 또는 `pyproject.toml`) 기준 `data/` 아래만 허용한다. LIVE는 sanitizer 설정에 `QA_BEMYAGENT_API_KEY`가 있어야 한다. 실행 절차는 DEPLOYMENT 10-2(T-109b, REV-022~025).
  - `qa-agent analyze`의 호출 수(AC-015, `report.cli.provider_call_count`)는 입력 가드레일이 막지 않은 시도 수다(재시도 포함, 시도마다 `guarded_send`가 Provider를 한 번 부른다). `logs/pack-build.jsonl`의 `pack_sha256`은 pack이 Sanitizer 고정점일 때(`sanitizer_fixed_point`) 전송 감사 `pack_sha256`과 같다. `--llm bemyagent`는 sanitizer 설정 `[secret_env].names`에 `QA_BEMYAGENT_API_KEY`가 있어야 하고, 없으면 Provider 설정을 읽기 전에 exit 2다(`qa-agent llm call`과 같은 규칙). 예상 밖 오류는 형식 이름만 출력하고 exit 1이다. (DEC-039, 실행 절차 DEPLOYMENT 10-3)
  - 응답의 `outputs[0].inputs.input_value`에 보낸 pack이 그대로 되돌아온다. 응답 전체를 저장하지 않고 텍스트와 필요한 메타데이터만 남긴다.
- **버전 고정**: 평가할 때는 릴리즈별 주소(`<slug>-<hash>`)를 사용해 모델과 프롬프트를 고정한다.

**Evidence Pack (입력, pack_version 1)**: 허용 필드만 둔다(AC-019).
```json
{
  "pack_version": "1",
  "contract": "triage-v1",
  "cluster": {"test_key": "...", "tool": "vitest", "occurrences": 1},
  "deterministic_facts": {"check_status": "FAIL", "attempts": [{"n":1,"status":"FAILED"}],
                          "base_status": "PASSED", "changed_files_count": 3},
  "evidence": [
    {"ref": "E1", "kind": "failure_message", "source": "junit:vitest.xml#<case>", "text": "..."},
    {"ref": "E2", "kind": "stack_excerpt",   "source": "junit:vitest.xml#<case>", "text": "..."},
    {"ref": "E3", "kind": "diff_hunk",       "source": "git:<base7>..<head7>:<path>", "text": "..."},
    {"ref": "E4", "kind": "log_excerpt",     "source": "log:<job>/<step>#L120-L140", "text": "..."},
    {"ref": "E5", "kind": "test_source",     "source": "git:<head7>:<path>#L30-L60", "text": "..."}
  ],
  "allowed_categories": ["PRODUCT_DEFECT","TEST_DEFECT","ENVIRONMENT","FLAKY","TO_INVESTIGATE"]
}
```
- `cluster.test_key`는 `tool::file::<parser키>`다. file을 head에서 확인하지 못하면 `tool::::<parser키>`, step 클러스터는 `step::<job>::<step>`이다(DEC-029).
- `source`는 출처 표시 문자열이다. JUnit `source`(`junit:<file>#<name>`)의 이름 부분은 마스킹이 끝난 뒤 160자 이하로 줄이고 끝에 `...`을 붙인다. 이름이 빠진 `junit:<file>#...`일 수 있다. 이름 원문은 `cluster.test_key`에 있다. 소비자(T-111·T-112)는 `source`의 이름 부분을 파싱하거나 키로 쓰지 않는다.
- `#L<first>-L<last>`는 text가 걸친 줄 범위다. 빈 끝 줄도 한 줄로 센다. 자른 항목은 남은 줄 기준이고 마지막 줄은 일부일 수 있다. 마스킹이 여러 줄을 한 표식으로 합친 항목은 원래 범위를 유지한다.
- 자르기는 모두 마스킹 뒤에 한다. 마스킹 전에는 줄 단위로만 고른다(창·intake). intake보다 긴 줄은 `[LINE TOO LONG, OMITTED]`로 바꾼다. 크기 상한(12,000자)은 마스킹이 끝난 pack에 적용한다.
- source 자르기의 종료는 `sanitize_pack`이 문자열마다 따로 마스킹한다는 성질에 기댄다. Sanitizer를 문맥 의존으로 바꾸면 이 성질을 다시 확인한다.

**출력 스키마** (구조화 출력 카드의 필드와 타입. enum이 없으므로 로컬 Validator가 값 집합을 검사)
| Name | Type | As List | 로컬 검증 |
|---|---|---|---|
| category | str | – | `allowed_categories` 안의 값 |
| hypothesis | str | – | 1~600자, 보이는 문자 1개 이상, 제어 문자 금지 |
| evidence_refs | str | ✓ | 1개 이상, 모두 pack의 ref 안 (AC-023), 중복 없음 |
| suspected_files | str | ✓ | evidence source·text의 경로 토큰, 또는 `cluster.test_key`가 `tool::file::…` 형식(첫 구간 = `cluster.tool`)일 때 file 구간의 경로 토큰과 정확히 일치(정규화 없음). 중복 없음 (AC-023, DEC-026) |
| confidence | str | – | LOW / MEDIUM / HIGH |
| next_check | str | – | 1~300자, 보이는 문자 1개 이상, 제어 문자 금지 |
| insufficient_evidence | bool | – | true이면 category는 TO_INVESTIGATE, confidence는 LOW여야 함 |

**입력 가드레일(Sanitizer) 마스킹 규칙** (DEC-021, DEC-031, DEC-032, DEC-036, DEC-052)
- 한 패스에서 모든 탐지기가 같은 원문을 본다. 겹치는 탐지 구간은 합쳐 한 번에 마스킹하고, 이미 있는 표지는 자르지 않는다.
- 표지 종류는 합친 구간 안에서 가장 긴 탐지의 종류다(같으면 탐지기 목록 앞쪽). 건수는 결과에 남은 표지 하나당 1이다.
- 마스킹 결과를 다시 검사한다. 입력은 최대 3패스이고, 그 뒤 남은 탐지는 잔여로 보고 전송을 차단한다.
- 사용자 이름은 뒤따르는 사용자 경로 루트(`X:`/`X$` + 구분자 + `Users` + 구분자) 앞에서만 멈춘다. 다음 사용자 경로와 같은 줄의 비밀 키를 다른 탐지기가 볼 수 있게 하려는 것이다.
- URL userinfo로 끝나는 `@`는 이메일로 잡지 않는다(그 부분은 URL_CREDENTIALS가 가린다).
- SECRET_KV bare 값은 그대로 가리고, 같은 규칙의 두 번째 패턴(뒤따르는 비밀 키 + 구분자 앞에서 멈춤)으로 그 키의 값도 가린다. 기존 탐지 안에 드는 두 번째 탐지는 버리고, 표지 모양의 라벨은 키로 보지 않는다(FU-009, DEC-032).
- 토큰 접두(GitHub·JWT·API) 앞은 ASCII 영숫자만 막는다. GitHub·API는 경계만 바꾸고, JWT는 옛 경계 패턴에 새 시작을 같은 규칙의 두 번째 패턴(extra)으로 더한다(FU-010, DEC-036).
- PEM 개인키(`PRIVATE_KEY`, FU-018·DEC-052): 한 문자열 안에서 `BEGIN`~첫 `END`, `END` 없는 `BEGIN`~끝, 앞선 `BEGIN` 없는 `END`는 앞 블록 끝(없으면 텍스트 시작)부터, 머리·꼬리 없는 base64 줄(60~76자, 순수 hex 제외) 3줄 이상 연속 + 뒤의 짧은 줄 1개를 블록으로 본다. 블록은 줄마다 가려 줄 수와 `#L` 범위를 유지한다. PackBuilder가 창을 먼저 자르므로 머리줄 없는 조각을 잡는 ③·④가 필요하다. 탐지기 목록 맨 앞이다
- `sanitize_pack`은 문자열마다 따로 마스킹한다(PackBuilder 종료 전제, DEC-029).

**출력 가드레일(Validator) 순서** (처음 실패한 단계에서 멈춘다. DEC-026)
1. 전체 펜스 제거 후 JSON 파싱(실패 또는 안내문 → `PROVIDER_INVALID` `NOT_TRIAGE_JSON`, AC-022)
2. strict 스키마 검사(7개 필드 필수, 기본값 채우지 않음 → `SCHEMA_STRICT`)
3. 값 집합 검사(→ `PROVIDER_INVALID`)
   - category가 허용 값 안이고 NOT_RUN이 아님 → `CATEGORY_NOT_ALLOWED`
   - insufficient이면 TO_INVESTIGATE·LOW → `INSUFFICIENT_NOT_LOW`
   - 공백·폭 없는 문자(Default_Ignorable)만인 텍스트 금지 → `BLANK_TEXT`
   - `evidence_refs`·`suspected_files` 중복 금지 → `DUPLICATE_ITEM`(목록 길이가 pack 안으로 묶인다)
4. 근거 실존 검사(→ `REJECTED_UNGROUNDED` `REF_NOT_IN_PACK`/`FILE_NOT_IN_PACK`, 재시도 없음)
5. 문자 검사: 모든 문자열(목록 항목 포함)의 C0(탭·LF·CR 제외)·DEL·C1·양방향 제어 문자 → `PROVIDER_INVALID` `CONTROL_CHAR`
6. 개인정보 재검사(PRIV-003, → `OUTPUT_PII_RESIDUAL`/`OUTPUT_PII_UNMASKABLE`). 1패스 마스킹한 뒤 다시 검사하고, 남으면 저장하지 않는다(DEC-030, DEC-031)
7. `ACCEPTED`

`PROVIDER_INVALID`는 1회 재시도한다. 중복은 근거 검사 앞, 제어 문자는 근거 검사 뒤에 본다. 근거는 **전송한(마스킹된) pack** 기준이다. 주입한 추가 validator는 1~6을 통과한 뒤에만 실행되고 거부로만 바꿀 수 있다. 표시 쪽(리포트·화면)은 `suspected_files`·텍스트를 비신뢰 문자열로 다루고 남은 보이지 않는 문자·줄 구분자(U+2028 등)를 이스케이프한다.

판정 필드는 출력 계약에 아예 없다. LLM 출력은 판정 데이터 구조에 쓸 수 있는 경로가 없다(AC-024).

## 데이터 모델 (Phase 3, 요약)
```text
repository      (id, owner, name, UNIQUE(owner,name))
ci_run          (id, repository_id, gh_run_id, attempt, head_sha, head_branch, event, pr_number,
                 conclusion, started_at, completed_at, collected_at,
                 UNIQUE(repository_id, gh_run_id, attempt))
ci_job          (id, ci_run_id, name, conclusion, failed_step, log_ref)
raw_artifact    (id, ci_run_id, name, path, sha256, size, status[OK|EXPIRED|REJECTED],
                 UNIQUE(ci_run_id, name))
test_case       (id, repository_id, test_key, tool, UNIQUE(repository_id, test_key))
test_result     (id, ci_run_id, test_case_id, raw_artifact_id, status, duration_ms,
                 message_hash, message_excerpt_sanitized)
check_result    (id, ci_run_id, check_id, required, status, counts JSONB, reason)   ← 규약 v1
run_verdict     (ci_run_id PK, verdict, reasons JSONB, policy_version, rule_version)
failure_cluster (id, ci_run_id, cluster_key, category, decided_by[RULE|LLM|NONE])
analysis        (id, analysis_id, failure_cluster_id, attempt, provider, release_version, prompt_version,
                 input_hash, pack_size, masked_count, http_status, latency_ms, outcome, reason,
                 output JSONB, output_masked, output_mask_counts JSONB, created_at, UNIQUE(analysis_id))
```
- **원본과 정규화의 관계**: 모든 `test_result`는 `raw_artifact`를 통해 원본 파일과 sha256으로 역추적된다.
- **멱등성**: 유니크 제약 + upsert, artifact sha256 비교(AC-002, AC-028).
- **판정과 분석의 분리**: `run_verdict`는 Judge만 쓰고, `analysis`는 Provider 경로만 쓴다(AC-024).
- **제약(T-301)**
  - 값 집합 열은 도메인 enum 값의 CHECK다. 열: `raw_artifact.status`, `failure_cluster.decided_by`·`category`, `test_case.tool`, `test_result.status`, `check_result.status`, `run_verdict.verdict`, `analysis.outcome`. enum이 바뀌면 새 마이그레이션이 필요하다. 표의 `[A|B]` 표기는 CHECK와 값 집합이 정확히 같아야 한다(테스트가 확인한다).
  - `raw_artifact`의 `OK` 행은 sha256·size가 있다.
  - `analysis.output`은 `ACCEPTED`일 때만 값이 있고, 그 밖에는 SQL NULL이다. `output_masked`는 `ACCEPTED`일 때만 참이다.
  - nullable JSONB(`analysis.output`, `check_result.counts`)는 Python `None`을 SQL NULL로 저장한다(모델 `JSONB(none_as_null=True)`). `run_verdict.reasons`(기본 `'[]'`)와 `analysis.output_mask_counts`(기본 `'{}'`)는 NOT NULL이다. 이 두 열에는 None을 넘기지 않는다(T-302).
  - `failure_cluster.category`: 로더(T-302)는 NULL을 쓰지 않는다. 규칙 결정은 RULE 그대로다. 규칙 미결정은 마지막 attempt((created_at, attempt) 순)가 ACCEPTED면 그 category·LLM, 그 밖(분석 없음 포함)은 TO_INVESTIGATE·NONE이다. 분석 여부는 analysis 행으로 안다. CHECK는 NULL을 계속 허용한다.
- **적재 단위(T-302)**: raw_artifact는 저장된 파일 하나가 한 행(`<artifact>/<member>`, sha256·size = MANIFEST)이다. 만료 artifact는 artifact 이름으로 한 행(EXPIRED), 정책 JUnit이 거부되면 REJECTED다. test_result는 정책 검사 artifact의 모든 attempt × case다(attempt는 artifact 이름의 `-<n>`). ci_run은 적재 시점 최신 attempt의 값이고, collected_at은 첫 적재 시각을 유지한다. test_case·repository·raw_artifact·ci_run id는 다시 적재해도 같고, ci_job·test_result·check_result·failure_cluster·analysis id는 새로 매겨진다.
- **원문(T-302)**: 메시지는 `message_excerpt_sanitized`(마스킹 → 500자 → 잔여 탐지 시 NULL)만 저장한다. test_key·job·step·artifact 이름은 식별자 원문이다.
- **analysis 재적재(T-302)**: 다시 적재하면 cascade로 analysis가 지워진다. 그 run에 저장된 analysis_id가 새 적재에 모두 있지 않으면 그 run은 거부하고, `--discard-analysis`일 때만 허용한다. `analysis.jsonl`은 줄마다 필드 형식을 검사하고, 틀리면 DB 접속 전에 exit 2다(줄 번호·필드 이름만). LLM 대상이 아닌 클러스터를 가리키는 기록은 넣지 않는다(notes `analysis_not_linked`). rebuild는 아직 수집 run step 로그를 읽지 않는다(FU-014).
- **삭제 단위**: `ci_run`을 지우면 그 run의 ci_job·raw_artifact·test_result·check_result·run_verdict·failure_cluster·analysis가 함께 지워진다(purge·재적재 단위, PRIV-005). `repository`·`test_case`는 남는다. `analysis`는 원본에서 다시 만들 수 없으므로 재적재할 때 `analysis.jsonl`에서 다시 넣는다.
- **타입**: id는 `BIGINT GENERATED BY DEFAULT AS IDENTITY`, 시각은 `timestamptz`, `gh_run_id`는 BIGINT다.
- **analysis 연결**: 레코드의 `run_id`·`cluster_ref`는 로더가 `failure_cluster_id`로 바꾼다. 클러스터 없는 `qa-agent llm call` 기록은 DB에 넣지 않는다.
- **모델 = 마이그레이션**: DB 없는 테스트가 표마다 `CreateTable` 컴파일 절 집합과 offline `alembic upgrade head --sql` 절 집합, `CREATE INDEX` 집합을 비교한다(CI에서 실행된다). 마이그레이션에 `CREATE TABLE`·`CREATE INDEX` 외 문장(예 `ALTER TABLE`)이 생기면 이 테스트가 실패하므로, 0002를 만들 때 비교 방식을 함께 바꾼다.
- **접속 URL(T-301)**: URL 객체는 `store.db.database_url()`로만 만든다(`QA_DATABASE_URL` 원문 검사). 원문에 `@`가 2개 이상이거나, `@`가 있는데 사용자명이 파싱되지 않거나, 호스트에 `@`가 남으면 URL 없는 `DatabaseUrlError`로 거부한다. 메시지와 예외 체인에는 URL이 없다. `redact_url`은 문자열이면 같은 규칙으로 표지 문자열을 주고, URL 객체면 host·database·query의 `@`만 볼 수 있다. 그래서 `make_url`·`URL.create`로 외부 문자열을 바로 만든 객체는 `ab@[…]@`·`ab@…?…@` 형태를 가리지 못한다(REV-032).

## API (읽기 전용, 127.0.0.1)
| 메서드 | 경로 | 내용 |
|---|---|---|
| GET | `/health` | 상태 |
| GET | `/runs?repo=&branch=&verdict=&limit=` | run 목록 |
| GET | `/runs/{id}` | 판정, 검사, 클러스터, 분석 요약 |
| GET | `/runs/{id}/report.md` | Markdown 리포트 |
| GET | `/compare?base=&target=` | 비교 결과 |
| GET | `/tests/{test_key}/history` | 테스트별 이력 |

쓰기 작업은 CLI만 한다: `collect`, `judge`, `analyze`, `report`, `compare`, `verify-archive`, `eval run|score`, `purge`. 그래서 MVP에는 인증이 필요 없다(DEC-009). 계약은 `docs/api/openapi.json`으로 생성하고 `--check`로 확인한다.

## 실패 처리·관측성·성능 / 배포·복구
| 상황 | 처리 |
|---|---|
| GitHub 403(rate limit) 또는 5xx | 지수 백오프 최대 3회, 이후 수집 실패를 보고(부분 저장 없음) |
| artifact 만료 | `raw_artifact.status=EXPIRED` → 해당 검사 `NOT_RUN(evidence_expired)` → `BLOCKED` |
| XML 거부 또는 파싱 실패 | `REJECTED` → `NOT_RUN(evidence_unreadable)` |
| be-myagent 429 / 5xx / 타임아웃 | 백오프 최대 3회 / 재시도 1회 → `PROVIDER_ERROR`, 클러스터는 `TO_INVESTIGATE` |
| HTTP 200인데 답이 아닌 응답(세션 제한 안내, `guardrail.blocked=true` 등) | `PROVIDER_INVALID` (AC-022) |
| be-myagent 그 밖의 4xx(본문이 없을 수 있음. 실측: 인젝션 pack에 본문 없는 403) | 재시도 없음 → `PROVIDER_ERROR`, 오류 본문을 JSON으로 가정하지 않음 |
| 입력 가드레일 잔여 탐지 | 전송 안 함 → `BLOCKED_BY_GUARDRAIL` (AC-035) |
| RawStore 읽기 무결성 위반(변조·미등재·링크) | `AnalyzeError("evidence integrity failed: <rel>")` exit 1, `report.md`·`comparison.json` 미생성(FU-016·DEC-050) |
| run 비교 불가(`base != PASS`·저장소/정책/시각 불일치) | `comparison_verdict=INCOMPARABLE`, Judge 판정 불변 + 경고(T-303·DEC-051) |
| DB 오류 | run 단위 트랜잭션 롤백 |

- **관측성**
  - JSON lines 로그(`data/logs/`)에 run_id와 analysis_id를 남긴다.
  - `analysis` 테이블이 LLM 호출의 기준 기록이다. be-myagent 모니터링에는 호출별 토큰이 없고 500 오류도 남지 않기 때문이다.
  - 토큰은 배포 시간대의 총 토큰을 호출 수로 나눠 추정하고, 추정치라고 표시한다.
- **성능**: NFR-001(실측해서 기록)
- **배포**
  - QA Agent는 로컬에서만 실행한다.
  - be-myagent 릴리즈는 **평가나 배치 작업 시간에만 배포하고 끝나면 배포를 중지한다.** 절차는 `DEPLOYMENT.md`에 둔다(T-108에서 작성).
- **복구**: 원본 저장소는 불변이라 DB는 언제든 원본에서 다시 만들 수 있다(`rebuild` 명령, Phase 3).

## 데이터 보존
| 데이터 | 위치 | 보존 | 삭제 |
|---|---|---|---|
| 원본 증적 | `D:\QA_agent\data\raw` (Git 제외) | 프로젝트 종료까지 | `purge --run` (AC-038) |
| 동결 백업 | `D:\QA_agent\evidence-archive` (Git 제외) | 영구 (정답 데이터 원본) | 수동만 |
| DB | Docker 볼륨(D 드라이브) | 원본에서 재생성 가능 | `purge` |
| be-myagent 측 | 외부 | **알 수 없음**(문서에 없음) → 보내는 내용을 최소화 | 해당 없음 |
| Git 포함 fixture | `tests/fixtures` | 최소로 자른 합성 데이터만 | — |

## 구성요소 필요성 및 시스템 연결
- **필요**: 백엔드(수집·판정·분석), DB(이력·비교·멱등), 최소 웹(시연·조회)
- **제외**: 회원가입·로그인(로컬 단일 사용자), 클라우드 배포, 큐·캐시·워커(배치는 CLI로 충분)
- **경로**: 브라우저 → HTTP(127.0.0.1) → FastAPI → PostgreSQL / CLI → GitHub API·be-myagent(HTTPS)

## 보안 설계 — 가드레일 4계층
| 계층 | 위협 | 완화 | AC |
|---|---|---|---|
| ① 입력 (외부 전송 전) | 개인정보·비밀값 유출, 과도한 데이터 전송 | 허용 필드 pack, 크기 상한, Sanitizer 마스킹, 잔여 탐지 시 차단, 전송 감사 로그 | 019, 034, 035, 037 |
| ② 출력 | 환각, 형식 위반, 응답 속 개인정보 | 스키마, 근거 실존, 값 집합, 재검사 | 021~023, 036 |
| ③ 행동 | LLM이 판정 변경·명령 실행·외부 조회 | 판정 필드가 출력 계약에 없음, 도구 카드 없음, 판정 후 단계에서 쓰기 경로 없음 | 024, 041, 042 |
| ④ 운영 | 키 유출, 과다 호출, IP 차단, 비용 | 환경변수 키, 로그 마스킹, 최소 권한 키(호출 대상 1개, 만료 설정), 호출 제한, 배포 시간대 관리 | 039, 040, 043 |

- **보호 자산**: GitHub 토큰, be-myagent API 키, 원본 증적(합성 데이터지만 비신뢰), 정답 라벨(평가 무결성)
- **신뢰 경계**
  - GitHub API에서 오는 입력 → 비신뢰(XML, 로그, 커밋 메시지)
  - be-myagent → 외부 수신자이자 비신뢰 응답
  - 로컬 API → 127.0.0.1, 읽기 전용
- **잔여 위험**
  - be-myagent의 데이터 보관과 처리 위치를 알 수 없다 → 합성 데이터 + 최소 전송으로 수용(DEC-006)
  - 정규식 탐지기는 미탐(false negative)이 생길 수 있다 → 잔여 탐지 + 허용 필드 구조로 보완하고, 미탐 사례는 코퍼스에 추가한다(알려진 한계: 이름 64자 상한·세 단어 방식, SECRET_KV 값 형태 잔여, 토큰 앞 경계, DEC-031·DEC-032·BL-010~012)
  - 플랫폼 쪽 "Guardrail 차단"은 우리 가드레일을 대신하지 않는다

## 주요 결정 ID / 미정 사항 / 승인
- 결정: DEC-001~DEC-013 (`docs/records/DECISIONS.md`)
- 미정
  - be-myagent 세션 한도와 HTTP 200 안내문의 실제 형태(T-108에서 재현 안 됨), 플랫폼 검사 차단 시 응답 형태, 인젝션 pack 403의 원인(T-109b 실제 호출 때 확인)
  - 사용할 모델
  - 정확한 패키지 버전(T-002)
- 승인: 2026-12-21 프로젝트 오너
