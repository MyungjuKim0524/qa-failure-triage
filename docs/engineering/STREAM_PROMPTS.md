# STREAM_PROMPTS — 병렬 줄기 A·B·C 시작 프롬프트

상태: 초안 v0.1 (2026-12-21, Main) | 근거: TASKS §병렬 실행 묶음, DEC-014, AGENT_PLAYBOOK §6.1

줄기 세션(코딩 에이전트)을 시작할 때 붙여 넣는 프롬프트다. 줄기마다 **현재 Task 하나**만 맡기고, 끝나면 보고하고 종료한다. 다음 Task는 새 세션에서 "현재 Task" 칸만 바꿔서 다시 시작한다.

## 0. 시작 전에 사용자가 할 일

1. **G0 확인**: 최신 `main`에서 `ruff`와 `pytest`가 통과하고(54개), `tests/unit/domain/test_architecture_contract.py`가 통과한다. 이것이 G0 게이트다.
2. **기준 SHA**: 줄기는 항상 최신 `main`에서 시작한다. `domain` 계약(`src/qa_agent/domain/**`)은 이 시점부터 동결이다. 변경이 필요하면 줄기는 직접 고치지 않고 보고에 적는다(TASKS 공통 규칙 4).
3. **worktree와 venv 만들기**(PowerShell, 줄기마다 1회). 메인 폴더의 venv를 worktree에서 쓰면 엉뚱한 코드를 테스트하고도 통과하므로, 별도 venv를 만들고 import 위치를 확인한다(FOUNDATION B-2).

```powershell
$env:PIP_CACHE_DIR='D:\dev-cache\pip'; $env:TMP='D:\dev-tmp'; $env:TEMP='D:\dev-tmp'
git -C D:\QA_agent pull --ff-only
# 줄기 이름 a / b / c 로 바꿔서 각각 실행. 브랜치는 첫 Task에 맞춰 짓는다.
git -C D:\QA_agent worktree add D:\QA_agent_wt\stream-a -b s-a/t-103-safexml main
python -m venv D:\QA_agent_wt\stream-a\.venv
D:\QA_agent_wt\stream-a\.venv\Scripts\python.exe -m pip install -c D:\dev-tmp\qa-constraints.txt -e "D:\QA_agent_wt\stream-a[dev]"
D:\QA_agent_wt\stream-a\.venv\Scripts\python.exe -c "import qa_agent; print(qa_agent.__file__)"
```

- 출력 경로가 `D:\QA_agent_wt\stream-a\src\...`로 시작해야 한다. 메인 폴더 경로가 나오면 시작하지 않는다.
- 브랜치 이름: A `s-a/t-103-safexml`, B `s-b/t-106-input-guardrail`, C `s-c/t-201-collector`.
- 오래된 worktree `D:\QA_agent_wt\g0-2`(T-108a, 병합 완료)는 승인 후 `git worktree remove`로 정리한다.
- 줄기 세션은 각자 자기 worktree 폴더를 작업 디렉터리로 하여 시작한다.

## 1. 줄기 추천 설정

| 줄기 | 첫 Task | 추천 모델 | 추론 강도 | 이유 |
|---|---|---|---|---|
| A 본 흐름 | T-103 SafeXml | Sonnet 5.5 | **high** (T-102·T-111은 medium) | XML 공격 방어(L2)와 판정·분류 규칙의 정확성이 핵심이다. 구현 범위는 명확하고 골든 파일 대조로 검증된다 |
| B 가드레일 | T-106 입력 가드레일 | **Opus 5.5** | **high** (T-110은 xhigh 검토) | L3. 마스킹 누락은 외부 전송 사고로 이어진다. 코퍼스 설계와 우회 시나리오 판단이 필요하다 |
| C 평가 준비 | T-201 Collector | Sonnet 5.5 | **medium** (T-207a 채점기는 high) | GitHub REST 수집과 해시 검증은 절차가 명확하다. 채점기는 평가 전체의 근거라 정확성을 올린다 |
| R 독립 검수(별도) | T-112 등 | **Opus 5.5** | high | 읽기 전용 새 세션. 구현 세션과 분리 |

- 강도는 시작값이다. 같은 Task에서 테스트가 반복 실패하거나 설계 판단이 필요해지면 한 단계 올리고, 단순 반복이면 한 단계 내린다.
- 모델은 사용자가 `/model`로 바꾼다. 화면에서 실제 선택된 모델명을 확인한다(AGENT_PLAYBOOK §2.2).

## 2. 공통 프롬프트 (줄기 A·B·C에 그대로 사용)

`{{ }}` 칸만 아래 줄기별 블록으로 채운다.

```text
당신은 QA Agent(qa-failure-triage) 프로젝트의 줄기 {{STREAM}} 코딩 세션이다. 모드는 BUILD다. 작업 디렉터리는 {{WORKTREE}}이다.

[먼저 읽을 것 - 이것만]
1. AGENTS.md, docs/CURRENT_STATE.md
2. docs/engineering/TASKS.md 의 「병렬 실행 묶음」 중 "모든 줄기 공통 규칙"과 이 줄기 행, 그리고 현재 Task 행
3. 현재 Task의 REQ·AC가 있는 docs/planning/PRD.md 절과 docs/engineering/ARCHITECTURE.md 의 해당 절
4. docs/guidelines/AGENT_PLAYBOOK.md §6.1, docs/guidelines/SECURITY.md 의 {{SECURITY_SECTIONS}}
저장소 전체나 evidence-archive/ 를 일괄 로딩하지 않는다.

[현재 Task] {{TASK}}
- 검증 수준: {{LEVEL}}
- 완료 조건: TASKS.md 의 해당 행을 따른다.
- 선행 Task는 모두 main 에 병합되어 있다. 후속 Task는 시작하지 않는다.

[작업 시작 게이트 - 하나라도 아니면 STOP 하고 보고]
- python -c "import qa_agent; print(qa_agent.__file__)" 의 출력이 이 worktree 경로({{WORKTREE}}\src\...)로 시작한다.
- 브랜치는 {{BRANCH}} 이며 최신 main 에서 분기했다.
- main 에서 ruff 와 pytest 가 통과한다(시작 기준선 기록).

[쓰기 허용 경로 - 이 밖은 읽기만]
{{WRITE_PATHS}}

[금지]
- 다른 줄기의 쓰기 경로 수정, src/qa_agent/domain/** 수정(동결, 계약이 부족하면 필요한 필드·이유·영향 줄기를 보고에 적는다)
- pyproject.toml·의존성 변경(목록 밖 패키지가 필요하면 먼저 질문)
- docs/ 편집(TASKS·CURRENT_STATE·DECISIONS·VERIFICATION 포함. 문서 수정이 필요하면 보고에 적는다)
- evidence-archive/ 와 SUT 쓰기, 비밀·개인정보 원문 출력, 외부 네트워크 호출(승인된 것 제외)
- 가드레일 코드와 테스트의 기준을 낮추는 일, 실패한 테스트를 약화해서 통과시키는 일
- 이 Task 밖의 기능을 미리 만드는 일

[진행 방식]
- 구현 전에 영향받는 AC를 나열하고, 테스트를 먼저 또는 함께 작성한다.
- fixture에 실제 로그를 넣을 때는 합성 데이터인지 확인하고 사용자 경로·토큰·메일 패턴이 없는지 스캔한다. 의심되면 커밋하지 않고 보고한다.
- 커밋 전: ruff check, pytest, 개인정보·비밀 스캔을 실행한다. 커밋 이메일은 저장소 로컬 설정(GitHub noreply)을 그대로 쓰고 전역 git 설정은 바꾸지 않는다.
- 커밋과 푸시는 자기 브랜치({{BRANCH}} 계열)에만 한다. main 에 병합하지 않는다. 강제 푸시, 태그, 원격 설정 변경은 금지다.
- 같은 오류를 2번 고쳐도 해결되지 않으면 멈추고 원인과 대안을 보고한다.

[보고 형식 - 끝나면 이것만 출력하고 종료]
1. Task ID, 브랜치, 최종 커밋 SHA
2. 변경 경로와 diff 요약
3. 실행한 명령과 실제 결과(ruff, pytest 통과 수, 신규 테스트 수)
4. AC별 충족 여부와 근거(테스트 이름)
5. 미검증·차단·위험, 계약 변경 요청, 범위 밖에서 발견한 문제
6. 문서 수정 제안
스스로 PASS/DONE 을 선언하지 않는다. 판정과 병합은 Main이 한다.
```

## 3. 줄기별 칸

### 줄기 A — 첫 Task T-103
| 칸 | 값 |
|---|---|
| STREAM / WORKTREE / BRANCH | A / `D:\QA_agent_wt\stream-a` / `s-a/t-103-safexml` |
| TASK | T-103 SafeXml: defusedxml 기반, 크기·깊이 상한. 표준 XML 파서는 쓰지 않는다 (AC-007: XXE, 엔티티 폭탄, 크기 초과, 깨진 XML 4종을 거부하고 `parse_status=REJECTED`, 해당 검사는 NOT_RUN 사유 evidence_unreadable) |
| LEVEL | L2 |
| SECURITY_SECTIONS | S1, S3, S8 |
| WRITE_PATHS | `src/qa_agent/{parsers,rules,evidence,report}/**`, `tests/unit/{parsers,rules,evidence,report}/**`, `tests/fixtures/junit/**`, `config/policy*.toml` |

이후 순서: T-102(medium) → T-104(high) → T-105(high) → T-107(medium) → T-111(medium) → T-112(검수는 Opus 새 세션). T-107은 T-106(줄기 B)이 병합된 뒤 시작한다. T-102의 fixture는 `evidence-archive/`를 **읽기만** 하여 일부를 잘라 커밋하며, 커밋 전에 개인정보 스캔을 한다.

### 줄기 B — 첫 Task T-106
| 칸 | 값 |
|---|---|
| STREAM / WORKTREE / BRANCH | B / `D:\QA_agent_wt\stream-b` / `s-b/t-106-input-guardrail` |
| TASK | T-106 입력 가드레일: 탐지기, Sanitizer, 잔여 탐지 시 차단, 합성 코퍼스 (AC-034, AC-035, AC-037. 코퍼스는 전부 마스킹, 차단 시 HTTP 0회. 탐지 대상은 PRD의 PRIV-001) |
| LEVEL | **L3** (독립 검수 필수. 이 세션은 구현만 하고 검수는 새 세션에서 한다) |
| SECURITY_SECTIONS | S3, S7 |
| WRITE_PATHS | `src/qa_agent/{guardrails,llm}/**`(단 `llm/flow/**`는 읽기 전용), `examples/replay/**`, `tests/unit/{guardrails,llm}/**`, `tests/fixtures/guardrails/**`, `config/sanitizer.toml` |

추가 지침: 코퍼스는 **합성 값만** 쓴다(실제 이메일·전화·토큰 금지, 예약 도메인 사용). 가드레일 기준을 낮추는 변경은 하지 않는다.

이후 순서: T-109a(high, 호출 제한·200 안내문 실패 처리) → T-110(high) → T-109b. **T-109b는 T-108 스파이크(사용자) 결과가 필요하다.**

### 줄기 C — 첫 Task T-201
| 칸 | 값 |
|---|---|
| STREAM / WORKTREE / BRANCH | C / `D:\QA_agent_wt\stream-c` / `s-c/t-201-collector` |
| TASK | T-201 Collector + RawStore: GitHub REST(runs, attempts, jobs, artifacts, logs), 매니페스트, `verify-archive`, 백업 가져오기, DiffSource·소스 조회의 GitHub 구현(읽기 전용) (AC-001~004: 백업과 같은 sha256으로 재수집) |
| LEVEL | L2 |
| SECURITY_SECTIONS | S2, S4, S8 |
| WRITE_PATHS | `src/qa_agent/{collect,eval}/**`, `eval/**`, `tests/unit/{collect,eval}/**`, `docs/planning/INJECTION_CATALOG.md`(T-202 때) |

추가 지침: GitHub 토큰은 환경변수 `QA_GITHUB_TOKEN`으로만 읽고 값은 로그·출력·fixture에 남기지 않는다. 테스트는 MockTransport와 `tests/fixtures`만 쓰고 실제 네트워크 호출은 하지 않는다. `evidence-archive/`는 절대 경로로 읽기만 한다.

이후 순서: T-207a(high, 채점기) → T-202(사용자 승인 필요: lab fork) → T-203~205.

## 4. 병합과 보고(Main)

- 줄기가 PR을 올리면 Main이 CI를 확인하고 병합한 뒤, **병합된 `main`에서 전체 테스트를 다시 실행**한다(줄기 보고를 그대로 믿지 않는다).
- 병렬화 지표(줄기별 소요 시간, 병합 충돌 수, 계약 변경 건수, 잘못된 import 경로 검출 건수, 보고와 재검증 불일치 건수)는 Main이 VERIFICATION에 기록한다. 측정하지 않은 단축 효과는 주장하지 않는다.
- 줄기 세션을 동시에 3개 띄울 수 있는지는 사용자 쿼터와 컴퓨터 부하에 달려 있다. 부족하면 B(가드레일)와 A를 우선하고 C는 뒤로 미룬다.
