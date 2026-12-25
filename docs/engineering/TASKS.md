# 로드맵 및 작업 명세

상태: APPROVED (계획) | 버전: 0.5 | 담당: 프로젝트 오너 / 승인: 프로젝트 오너 (병렬 실행 방식 승인 2026-12-21)
> 날짜는 **하루 약 12시간 투입** 기준 **목표**이며 보장이 아니다. 작업 하나는 1~2시간, 검증까지 포함한다. 모드는 기본 BUILD, 모델 등급은 Task별로 표시한다. 일정에 포함되지 않은 가정: 사용자의 승인·직접 작업(be-myagent, 라벨링)이 지연 없이 이루어짐, be-myagent 릴리즈 검수 약 30분(**실측: v0.1이 2026-12-22 22시 기준 28시간 넘게 검수 중**, 대응은 DEC-022), 세션 제한이 문서대로 동작.
> v0.2 변경: 병렬 실행(DEC-014) 도입. 실제 의존 관계를 재분석해 직렬이던 선행 관계를 정정하고, T-108a·T-109a/b·T-207a/b를 분리했다.
> v0.5 변경: 모델 선택을 측정 기반으로 변경(DEC-019, T-108·T-208). MVP 정의에 AC-050 추가.
> v0.4 변경: 검토에서 나온 보완 3건 반영. 평가의 독립 설계분(DEC-016, T-202), 자체 CI 품질 게이트(DEC-017, 선택 T-404a), 녹화 응답 재생(DEC-018, T-109b·T-402). MVP 100% 정의에 AC-048·049 추가.
> v0.3 변경: MVP 이후 선택 작업 T-405(CI 연동, DEC-015) 추가. MVP 100% 정의와 임계 경로는 바뀌지 않는다.

## Phase / 목표 / 의존성 / 종료 게이트
| Phase | 기간(목표) | 사용자 가치·기반 결과 | 종료 게이트 |
|---|---|---|---|
| P0 기반 | 12/21 **완료** | 저장소, 개발환경, 자체 CI | T-001~003 DONE, Actions 성공 |
| **G0 계약 고정** | 12/22 오전 | 줄기들이 공유할 도메인·LLM 계약과 be-myagent 준비물 | 계약 모델 ↔ ARCHITECTURE 대조 테스트 통과, 동결 SHA 기록 |
| **P1 얇은 버전 + LLM** (병렬 A·B·C) | 12/22 오후~12/24 | 백업한 실패 run을 넣으면 판정과 근거 기반 리포트가 나온다 | 실제 실패 5건 리포트, 가드레일 AC 전부 통과, 릴리즈 v0.x 호출 성공, **L3 독립 검수** |
| **P2 정답 데이터와 LLM 평가** | 12/24~12/26 (버퍼 ~12/31) | 효과를 수치로 확인한다 | 라벨 동결 해시, 교차 에이전트 라벨 검토, v1.0 동결, test 결과 채점, VERIFICATION 기록 |
| P3 영속화와 이력 (줄기 D) | 12/24~12/27 | 이력, 비교, 조회 API | 멱등 적재, 비교 AC, OpenAPI `--check` |
| P4 화면과 마무리 | 12/27~12/29 | 시연 가능한 공개 프로젝트 | 3화면, README, 보안 점검, **독립 검수** |
| P5 (P1 기능, 선택) | MVP 이후 | **T-405 CI 연동(F-108, 첫 번째 선택 작업)**, F-101 주장 vs 증적 대조 등 | 별도 승인 |

- **MVP 100% 정의**: P0 기능 F-001~F-012 전체 구현, PRD 완료 조건 AC-001~044와 AC-048~050 전부 PASS(사유가 있는 N/A 제외), 평가 결과 기록, L3 독립 검수 PASS. 이 밖의 기능은 MVP 이후다.
- **목표일**: MVP 12/29, LLM 평가 12/26. **한계일**(이후는 범위 축소 논의): MVP 1/2, LLM 평가 12/31(무료 기간).
- **임계 경로**: G0 → 줄기 A(T-103→102→104→105→107→111→112) → P1 독립 검수 → T-207b → T-208 → T-209 → T-403. 다른 줄기는 이 경로를 기다리게 하지 않도록 설계했다.

## Task 목록
표기: L=검증 수준, ✋=시작 전 사용자 승인·직접 작업 필요, 줄기: G0·A·B·C·D(코딩 세션), U(사용자 직접), M(Main 세션)

### P0 기반 (완료)
| ID | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|
| T-001 ✅ | Git 저장소, `.gitignore`, README 골격, 공개 원격 | – | – | L1 | 완료 |
| T-002 ✅ | FOUNDATION B: D 드라이브 venv·pip 캐시, `pyproject.toml`, ruff·pytest, Docker PG compose(작성만) | NFR-004 | T-001 | L2 | 완료(FOUNDATION C) |
| T-003 ✅ | 자체 CI(ruff + pytest + JUnit artifact) | NFR-002 | T-002 | L1 | 완료(run 50744444569) |

### G0 계약 고정 (병렬 시작 전 게이트, 두 Task는 서로 독립이라 동시 진행)
| ID | 줄기 | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|---|
| T-101 | G0-1 | 도메인 모델: CheckResult(규약 v1), TestCaseResult, RunVerdict, Category, 집계 불변식. **계약 모델**: EvidencePack(pack_version 1), TriageOutput, AnalysisOutcome(ARCHITECTURE §LLM 연동 계약과 1:1). **CLI 서브커맨드 등록 이음새**(영역별 `<area>/cli.py`의 `register()`를 `cli.py`가 불러옴) | REQ-004, REQ-007 | T-002 | L2 | 모델 단위 테스트 + **ARCHITECTURE 필드 표와 대조하는 테스트**, 동결 SHA 기록 |
| T-108a | G0-2 | be-myagent 준비물: 프롬프트 `src/qa_agent/llm/flow/triage-v1.md`(입력은 비신뢰 데이터, 출력 계약, 지시문 무시, 판정 필드 없음), **손으로 쓴 합성** 샘플 pack 5종(분류별 + 인젝션 문구 1건) `tests/fixtures/packs/`, 구조화 출력 필드 표, T-108 체크리스트를 `DEPLOYMENT.md` 초안으로 | AC-042 지원 | T-002 | L2 | 오너가 그대로 붙여 넣어 Playground에서 시험할 수 있음 |

### P1 얇은 버전 + LLM
| ID | 줄기 | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|---|
| T-103 | A | SafeXml(defusedxml, 크기·깊이 상한). 파서는 표준 XML 파서를 쓰지 않는다 | AC-007 | T-101 | L2 | 악성 XML 4종 거부 → **병합(PR #14, `801868d`)**. 기본 상한 5 MiB·깊이 64, DTD 전면 금지(DEC-020) |
| T-102 | A | JUnit 어댑터 3종 + 백업에서 잘라낸 fixture(커밋 전 개인정보 스캔) | AC-005, AC-006 | T-103 | L1 | AC-005 집계 정확히 일치, 한글 케이스 UTF-8 → **병합(PR #18, `ec86c27`)**. 재검증 기록 VERIFICATION REV-004. 콘솔 출력은 `errors="replace"`(U+203A는 cp949에 없음, T-107 인계) |
| T-104 | A | 정책 TOML + Judge(필수 job·파일·모듈, 0개 실행, 우선순위) | AC-008~012 | T-102 | L2 | 판정 테스트 + 백업 run 판정이 골든 파일과 일치 → **병합(PR #30, `a4590c8`)**. 검수 REVISE → PASS(VERIFICATION REV-009), 판정 해석은 DEC-024. UNSTABLE(AC-013)은 T-105에서 Judge 입력에 이전 attempt 이력을 더해 처리한다 |
| T-105 | A | Classifier: attempt 기반 flaky, 환경 시그니처, 클러스터링·메시지 정규화 | AC-013~015 | T-104 | L2 | 50027729111이 UNSTABLE로 판정 → **병합(PR #37, `b139a99`)**. 검수 REVISE → PASS(VERIFICATION REV-012), 판정·분류 해석은 DEC-027. 원인 미확인 재시도 성공도 UNSTABLE |
| T-106 | B | **입력 가드레일**: 탐지기, Sanitizer, 잔여 탐지 시 차단, 합성 코퍼스 | AC-034, AC-035, AC-037 | T-101 | **L3** | 코퍼스 전부 마스킹, 차단 시 HTTP 0회 → **병합(PR #16, `60a8865`)**. 독립 검수 3회(REVISE 2회 후 PASS, VERIFICATION REV-003). 해석·한계는 DEC-021 |
| T-107 | A | PackBuilder: 허용 필드, ref 부여, 크기 상한. 변경 diff·테스트 소스는 `DiffSource` 프로토콜로 받고(테스트는 가짜 구현), 실제 GitHub 구현은 T-201 | AC-019, AC-020 | T-105, T-106 | L2 | 실제 실패 5건 pack 생성(T-201 이후 실제 diff), 상한 준수 → **병합(PR #44, `896ac6f`)**. 검수 REVISE → REVISE → PASS(VERIFICATION REV-014), 해석은 DEC-029. 실제 실패 5건 + 참고 1건 pack 4,256~10,422자, 모두 건조 실행 ALLOWED·잔여 0(외부 전송 없음, DEC-028). **크기 상한은 마스킹이 끝난 문자열에 적용한다**(마스킹 표식이 원래 값보다 길 수 있음, T-106 검수). `DiffSource` 시그니처는 T-201 구현(`changed_files`, `file_text`)과 대조 **T-110 인계(REV-011)**: ① pack `test_key` 형식 확정(PRD·프롬프트는 `tool::file::classname::name`, parser는 `classname::name`. 형식이 다르면 DEC-026의 file 구간 인정 효과가 0) ② log_excerpt의 ANSI 이스케이프 제거(색상 코드가 붙은 경로는 근거로 인정되지 않음) ③ 러너 절대 경로 때문에 생기는 근거 오거부율을 T-112와 함께 측정 **T-105 인계(REV-012)**: ① `TestCaseResult.message_hash`는 None이므로 클러스터의 `message_hash`를 쓴다 ② step 클러스터의 `tool`은 job의 첫 검사 tool(임의 값)이고 `message_hash`는 step 이름의 해시다 ③ 저장·리포트 때 `classify-1` 규칙 버전도 기록 |
| T-108 ✋ | U | **be-myagent**(사용자 직접): Agent `qa-failure-triage` 생성, T-108a의 프롬프트로 플로우 구성(도구 카드 없음), Playground 시험(Sonnet·Opus 계열 모두, DEC-019) → 릴리즈 v0.1 → 배포 → **스파이크 측정**(응답 경로, 세션 동작, 200 안내문, 지연, 모델) → 배포 중지. 측정은 합성 샘플만 사용 | AC-042, DEC-005 | T-108a | L2 | 측정 결과를 M에게 전달 → VERIFICATION 기록, 키는 환경변수로만. **완료(2026-12-22)**: v0.1이 검수에 멈춰 v0.2(Opus 계열, 검수 3분)로 스파이크를 했다. 결과는 DEPLOYMENT 10-1, VERIFICATION MEAS-001. 스크립트의 요청 본문 문제는 INC-001. Sonnet 후보는 v0.3으로 다시 신청 |
| T-109a | B | LLMProvider 프로토콜, FakeProvider, BeMyAgentProvider(문서화된 요청·응답 형태, MockTransport), 호출 제한·백오프·감사 로그, **HTTP 200 안내문을 실패로 처리** | AC-021, AC-022, AC-025, AC-039, AC-040 | T-101 | **L3** | MockTransport 테스트 통과. **전송 경로는 `guarded_send` 하나뿐이고 `JsonlAuditLog`를 연결한다**(AC-037이 모든 호출에 적용되도록, T-106 검수) → **병합(PR #22, `aed34e9`)**. 독립 검수 REVISE 후 PASS(VERIFICATION REV-005). T-110·T-112 인계 사항은 REV-005 기록 사항 |
| T-109b | B | 스파이크 결과 반영(응답 경로, `session_id` 사용 여부) + 실제 호출 1회(합성 샘플) + **ReplayProvider**(녹화 응답 재생, 네트워크 없음, 미등록 pack은 명시적 오류)와 `examples/replay/` 녹화본(T-108 스파이크의 **합성 pack 응답 중 Validator 통과분**, 모델명·릴리즈·기록 시각 포함. 릴리즈가 없으면 T-108 6단계 Playground 응답을 출처 `playground`·릴리즈 `없음`으로 쓴다, DEC-022) | AC-025, AC-048 | T-108, T-109a | L2 | 실제 응답이 Validator를 통과하는 기록, 재생 테스트 통과(네트워크 차단 상태). 릴리즈가 없으면 녹화·재생 부분만 먼저 병합하고 실제 호출 1회(AC-025)는 승인 후. **T-108 결과 반영(MEAS-001)**: ① `guardrail.blocked=true`이면 `PROVIDER_INVALID`(재시도 없음) ② 녹화본은 응답 전체가 아니라 정본 텍스트와 메타데이터만 저장(응답에 pack이 되돌아옴) ③ "요청 본문에는 문서에 적힌 필드만 들어간다" 테스트(INC-001 재발 방지) ④ 녹화본 원천은 `data/spike/` c1~c4·c6~c8(v0.2, Validator 통과분) ⑤ 실제 호출과 같은 배포 시간에 pack-05 새 세션 1회와 인젝션 문구를 뺀 변형 1회로 403 원인 분리 **시작(오너 사전 승인 2026-12-26, DEC-033 갱신). 작업 범위(구현 세션은 이 칸을 원본으로 한다)**: ① 브랜치 `s-b/t-109b-replay`(origin/main에서 새로) ② Provider 보완(MEAS-001): `guardrail.blocked=true`이면 `PROVIDER_INVALID`(재시도 없음), 응답 경로 확정, `session_id` 사용 여부는 MEAS-001 근거로 정해 보고(기본안: 보내지 않고 pack마다 새 세션) ③ 요청 본문에는 문서에 적힌 필드만 들어간다는 테스트(INC-001 재발 방지, 문자열 아닌 값·숨은 속성 포함) ④ ReplayProvider: 녹화본을 pack 정본(직렬화) 해시로 찾아 재생, 네트워크 없음(소켓 차단 상태 테스트), 미등록 pack은 명시적 오류 ⑤ `examples/replay/` 녹화본: `data/spike/` c1~c4·c6~c8 중 Validator 통과분의 정본 텍스트와 메타데이터(모델명·릴리즈·기록 시각·출처)만. 응답 전체·되돌아온 pack·로컬 경로·계정 이름은 넣지 않고, 녹화본 비밀·개인정보·로컬 경로 검사 테스트를 둔다 ⑥ 실제 호출(AC-025) 준비: 영역 CLI(예: `qa-agent llm call --pack <file> --out <Git 제외 data/ 경로>`)로 합성 샘플 1회, pack-05 새 세션 1회, 인젝션 문구를 뺀 변형 1회(403 원인 분리). 키·주소는 환경변수로만 읽고 출력에는 정본 텍스트·메타데이터·HTTP 상태만 남긴다. **구현 세션은 실제 호출을 하지 않는다.** 실행은 오너가 자기 PowerShell 창에서 한다(MEAS-001 방식, AI 세션은 키를 보지 않음). 결과 기록은 Main이 한다 ⑦ 가드레일(`guardrails/**`) 동작 변경 없음. 필요하면 STOP 하고 보고 ⑧ 검증: ruff check·format, pytest 전체, 네트워크 차단 재생 테스트, 추가 줄·녹화본 비밀 스캔. 허용 경로는 줄기 B 행. L2이며 외부 전송 경로라 Main이 독립 검수 1회를 띄운다 **검수 REV-022: REVISE(블로커 0, should-fix 4, nit 8, 2026-12-26). REVISE 1회차 범위(수정 세션은 이 칸을 원본으로 한다)**: ① 같은 브랜치 `s-b/t-109b-replay`. 허용 경로 `src/qa_agent/llm/**`, `tests/unit/llm/**`(필요하면 `examples/replay/**`). guardrails·docs·의존성 변경 없음, 기존 테스트 기대 약화 없음 ② (SF-1) 결과 파일의 원문 `text`는 전체 펜스 하나 제거(Validator와 같은 규칙) → 중복 키를 거부하는 파싱 → 결과가 `record.output`과 같을 때만 남기고, 아니면 `text=null`과 사유 코드. 테스트: 최상위·중첩 중복 키의 앞 값(합성 메일·`password=`)이 결과 파일에 없고 `output`은 유지 ③ (SF-2) 분석 뒤 이번 실행에서 덧붙은 로그 줄도 누출 검사. 걸리면 exit 3, 걸린 파일 이름만 출력하고 공유 금지 안내(또는 임시 로그 후 통과 시 덧붙임, 택한 방식과 이유 보고). 테스트: 드라이브 경로·PC 이름·host가 든 ACCEPTED 답에서 exit 3, 값 미출력 ④ (SF-3) 테스트: `server` 헤더 = host, 403 오류 코드 = host, hypothesis에 URL, 대문자 host에서 각각 exit 3이고 파일 없음. 출력 가드레일이 마스킹한 답에서 `text` null·`output_masked` true. 검수 변이 M5·M7·M14 KILLED ⑤ (N-1) host·URL `casefold` 비교, 값마다 JSON 이스케이프 형태도 검사 ⑥ (N-2) `--out` 기준을 저장소 루트(위로 `.git` 또는 `pyproject.toml`)로, 저장소 안이면 `<root>/data` 아래만. 하위 폴더 cwd에서 `../docs` exit 2 테스트 ⑦ (N-4) `_KEY_OK.fullmatch`, 끝 줄바꿈 키 거부 테스트 ⑧ (N-3·N-5·N-6) LIVE에서 sanitizer 설정에 `QA_BEMYAGENT_API_KEY` 포함 확인, observer 예외 동작 docstring, OSError는 옵션 이름 메시지로 ⑨ 검증: ruff check·format(llm), pytest 전체, 소켓 차단 `tests/unit/llm`, 검수 변이 스크립트 `D:\dev-tmp\review-b-t109b\mutate.py` M5·M7·M14 KILLED(나머지 회귀 없음), 추가 줄 비밀 스캔. 보고에 오너 블록 기대 출력을 갱신(블록 문서 반영은 Main, DEPLOYMENT 10-2) |
| T-110 | B | **출력 가드레일**: Validator(JSON, 스키마, 근거 실존, 값 집합, 개인정보 재검사), 판정 불변 속성 테스트, 인젝션 테스트 | AC-023, AC-024, AC-036, AC-041 | T-106, T-109a | **L3** | 속성 테스트 통과 → **병합(PR #35, `5d27053`)**. L3 독립 검수 REVISE → PASS(VERIFICATION REV-011), 해석은 DEC-026. 범위 밖 발견은 FU-005·BL-005 |
| T-111 | A | Markdown 리포트(섹션 순서, "후보" 표기, ref 링크). LLM 분석은 계약 모델과 FakeProvider 결과로 시험 | AC-026 | T-105, T-101 | L1 | 골든 리포트 일치 **T-110 인계**: `suspected_files`·hypothesis는 비신뢰 문자열이다. 텍스트로만 표시하고 남은 보이지 않는 문자·줄 구분자(U+2028 등)는 이스케이프한다(DEC-026) **T-107 인계(REV-014)**: `source`는 표시용이다. 끝의 `...`은 잘림 표식이고 `junit:<file>#...`은 이름이 빠진 형태다. 범위 링크의 마지막 줄은 일부일 수 있다. **시작(오너 승인 2026-12-26, DEC-033). 작업 범위(구현 세션은 이 칸을 원본으로 한다)**: ① 브랜치 `s-a/t-111-report`(origin/main에서 새로) ② 입력: run 판정·검사 상태·클러스터(결정적 결과), `ClusterAnalysis`(LLM 결과, 계약 모델), pack(ref·source). 출력: Markdown 문자열. 순수 함수로 두고 I/O는 하지 않는다(ARCHITECTURE 의존 방향) ③ AC-026 섹션 순서: 판정 / 미실행·불안정 / 사실(결정적) / 원인 후보(LLM, 근거 ref 표시) / 판단 보류·미검증. LLM 문장에는 "후보" 표기와 근거 링크가 있다. LLM 결과가 없거나 거부·실패면 그 사실과 상태만 적는다 ④ 비신뢰 문자열(`suspected_files`·hypothesis·test 이름·source)은 텍스트로만 표시하고 Markdown·HTML로 해석되지 않게 이스케이프한다. 남은 보이지 않는 문자·줄 구분자(U+2028 등)도 이스케이프한다(DEC-026). 링크 대상은 pack에 있는 ref에서만 만든다 ⑤ `source`는 표시용이다. 끝의 `...`은 잘림 표식, `junit:<file>#...`은 이름이 빠진 형태로 표시한다. 범위 링크의 마지막 줄은 일부일 수 있다(DEC-029) ⑥ 판정 경로 불변: 리포트는 판정 결과를 읽기만 하고 LLM 결과로 판정·검사 상태를 바꾸지 않는다(DEC-001, AC-024) ⑦ 테스트: 골든 리포트(합성 run 2~3종: 실패+후보 수용, LLM 거부·미호출, 미실행·불안정 포함), 섹션 순서, 이스케이프(Markdown 특수 문자·HTML·U+2028·양방향 문자), FakeProvider 결과 ⑧ 검증: ruff check·format, pytest 전체, 추가 줄 비밀 스캔. 허용 경로 `src/qa_agent/report/**`, `tests/unit/report/**`(줄기 A 행). 외부 전송 없음 **검수 REV-019: REVISE(블로커 0, should-fix 1, nit 8, 2026-12-26). 이탈 (a) `ClusterAnalysisLike` Protocol·(c) 템플릿 미사용 수용, (b) 문서 안 앵커 링크는 T-111 범위에서 수용(AC-027은 T-112 인계). REVISE 1회차 범위(수정 세션은 이 칸을 원본으로 한다)**: ① 같은 브랜치 `s-a/t-111-report`에서 고친다. 허용 경로는 위와 같고 docs·의존성 변경 없음 ② (필수, SF-1) `test_report_readonly.py`의 import 검사: 상대 import(`level > 0`)는 `qa_agent.report` 기준 절대 이름으로 바꿔 검사하고, `ImportFrom`의 가져오는 이름마다 `module.name`도 검사한다. 검사기 자체 테스트: `from ..llm import analysis`, `from qa_agent import llm`, `import qa_agent.llm as x`, `from qa_agent.llm.fake import ok`는 걸리고 `from qa_agent.rules.judge import JudgeResult`는 통과. `FORBIDDEN_IMPORTS`에 `qa_agent.store`·`qa_agent.api`·`qa_agent.web`을 더하고, `__setattr__`·`__delattr__` 호출, 첨자 대입, `del`의 속성·첨자 대상을 정적 검사에서 금지한다. 검수 변이 M11·M12가 잡혀야 한다 ③ (N-1) 깨진 `CheckResult.status`·`RunVerdict.reasons`(비문자열)에서 예외 없이 `code()`로 표시 ④ (N-2) 숫자 슬롯(`counts`·`occurrences`·`attempts[].n`·`changed_files_count`)은 `type(v) is int`일 때만 그대로, 아니면 `code()` ⑤ (N-3) 링크는 근거 목록에 앵커가 있는 ref에만 만든다(또는 인용된 ref는 50건 상한과 무관하게 목록에 넣는다). 링크 대상 ⊆ 앵커를 테스트로 고정 ⑥ (N-4) 600자 상한을 표시 문자 기준(`{U+XXXX}` 확장 뒤)으로 적용하고 스팬 구조 유지를 테스트 ⑦ (N-5) 적대 `build()`에 BLOCKED reason, N/A reason, `flaky.check_id`, pack이 있는 보류 클러스터, 대상이 아닌 analyses 키를 더하고, `EvidenceItem.model_construct(ref='E1"><script>')` pack에서 앵커·굵은 ref가 생기지 않음을 시험(M9 검출) ⑧ (N-6) `_RANGE_END`의 `$`를 `\Z`로 (N-7) 미실행 검사 목록에도 50건 상한 (N-8) 골든 `llm_not_accepted` C3 가설을 C3 pack에 맞게 고치고 골든 재생성은 바뀐 부분만 ⑨ 검증: ruff check·format --check(report), pytest 전체, 검수 변이 스크립트 `D:\dev-tmp\review-a-111\mutate2.py`의 M11·M12 KILLED, 추가 줄 비밀 스캔. 기존 테스트·골든 기대를 약화하지 않는다 **병합(2026-12-26)**: 수정 `f6e0907` → 재검수 REV-020 PASS(nit 3). PR #56 병합 `fa4f98e`(PR CI `51827619221` success). `main`에서 ruff 통과, pytest **2252 passed**, push CI `51827775048` success. 근거 링크는 문서 안 앵커 `#c<클러스터>-e<번호>`이고 그 클러스터 pack ref 가운데 근거 목록에 앵커가 있는 것에만 만든다(근거 목록 = 앞 50개 + 후보가 인용한 이후 ref). 원본 위치는 `source` 문자열로 보인다(`git:` URL은 T-112, DEC-034). 비신뢰 문자열 표시 규칙은 DEC-035. 섹션 제목 `report.SECTION_TITLES`, 형식 `report-1`. LLM 결과는 `ClusterAnalysisLike` Protocol로 받는다 |
| T-112 | A | CLI `qa-agent analyze --run-dir`, 실제 실패 5건 끝까지 실행(실제 LLM 호출은 T-108·T-109b 이후) + **P1 독립 검수(새 세션, 가드레일 중심)** | AC-027 | T-107, T-110, T-111, T-201 | **L3** | 리포트 5건, 검수 기록 **T-110 인계**: 실제 Judge로 AC-024 재확인과 역방향 import 검사(rules가 llm·guardrails를 import하지 않음), CLI는 `TriageAnalyzer(validator=None)`·`environ=None` 기본값 **T-105 인계**: AC-015 Provider 호출 수 = `llm_targets` 수 확인, GitHub API 로그 zip(`logs/attempt-<n>/…`)에서 step 출력을 꺼내는 로더, 실제 attempt별 artifact 목록·만료 순서·job 목록 확인(DEC-027 재검토 입력) **T-107 인계(REV-014)**: ① `BuiltPack.mask_report`를 감사 로그에 연결(미리 마스킹된 pack은 감사 `mask_count`가 0) ② PR base 정의(첫 부모 대신 직전 성공 run head 검토, 5건 중 3건은 첫 부모 기준 변경이 문서뿐) ③ `classify-1` 등 규칙 버전 기록 ④ base 없음·DiffSource 없음일 때 `changed_files_count` 0의 처리(`notes` 저장 또는 오류) ⑤ 러너 절대 경로(5건 중 1건)는 채점 쪽 접두 제거 규칙을 사전 등록 ⑥ `source` 이름 부분을 파싱하지 않고 `cluster.test_key`를 쓴다 ⑦ 최종 pack이 Sanitizer 고정점인지 확인(FU-006 검수 N4) **T-111 인계(REV-019)**: ① AC-027 링크 대상(오너 결정 2026-12-26, DEC-034): 앵커와 `source` 문자열은 그대로 두고, `git:` 근거에만 신뢰된 run 메타데이터(`CollectionIndex.repo`, attempt `head_sha`)와 엄격히 검증한 pack `source`로 커밋 고정 blob URL을 더한다. `render_report` 선택 인자로 받고 없으면 출력 byte 동일. 적대 `source`에서 URL이 생기지 않는 테스트 포함. `log:`·`junit:`은 URL 없음 ② PackBuilder `notes`·`changed_files_count` 0 의미를 리포트에 넣을지 정한다(`render_report` 선택 인자) ③ pack이 없는 클러스터·플레이키 `test_key`·`verdict.reasons`는 마스킹되지 않은 Judge 값이다. T-405 job summary 공개 전에 표시 마스킹 여부를 정한다 ④ 역방향 import 검사는 상대 import와 `from qa_agent import x` 형태까지 보고, 하위 프로세스에서 `import qa_agent.<순수 모듈>` 뒤 `sys.modules`에 어댑터가 없는지도 본다(REV-019 SF-1, REV-020 nit-1). 지금 `rules.judge`가 `parsers`를 import해 `import qa_agent.report`가 `qa_agent.parsers`를 적재한다(REV-020, BL-014): 허용 예외로 기록하거나 고친다 ⑤ 리포트 입력은 `analyses[cluster.cluster_key]`, LLM 미호출이면 `analyses`를 비운다 **시작(오너 사전 승인 2026-12-26, DEC-033 갱신). 작업 범위(구현 세션은 이 칸을 원본으로 한다)**: ① 브랜치 `s-a/t-112-analyze`(origin/main에서 새로) ② CLI `qa-agent analyze --run-dir <dir> [--llm none|fake|bemyagent] --out <dir>`: run 폴더(`evidence-archive/runs/<id>` 형식) → parse → judge → classify → PackBuilder → (LLM) → `render_report`. 기본 `--llm none`. 영역 `cli.py` 이음새에 등록하고, CLI 모듈은 어댑터로 둔다(리포트 순수성 정적 검사 대상은 `markdown.py`·`text.py`·`__init__.py`로 명시, 검사 기준은 낮추지 않음). 출력은 저장소 밖 또는 Git 제외 `data/`. `evidence-archive/`는 읽기만 ③ LLM 전송은 입력 가드레일을 통과한 pack만(DEC-006), `TriageAnalyzer(validator=None)`·`environ=None` 기본값(T-110 인계), 키·주소는 환경변수로만, `BuiltPack.mask_report`를 감사 로그에 연결(T-107 ①) ④ 위 인계 처리: T-110(실제 Judge로 AC-024 재확인, 역방향 import 검사 + 하위 프로세스 `sys.modules` 검사, BL-014 처리 제안), T-105(AC-015 호출 수 = `llm_targets` 수), T-107 ①~⑦, T-111(REV-019) ①~⑤(① DEC-034 `git:` URL 포함). 판정·분류 결과를 바꾸는 결정(T-107 ② PR base 정의, ④ `changed_files_count` 0, ⑤ 러너 절대 경로)은 근거·선택지를 보고에 적고, 판정 경로를 바꿔야 하면 STOP·ASK ⑤ 대상 run: EVALUATION_PLAN GT-REAL(실패 run 5건 + RERUN 1건)과 PROBE·BASE run. 오프라인 끝까지 실행(`--llm none`, `--llm fake`)으로 리포트를 만들고 결정성을 확인한다 ⑥ 실제 LLM 호출 준비: 오너가 자기 PowerShell 창에서 실행할 명령과 기대 출력을 보고에 적는다. **구현 세션은 실제 호출을 하지 않는다.** GT-REAL은 test split이므로 v1.0 동결 전에는 실제 LLM을 실행하지 않는다(오너 결정 2026-12-26, DEC-037). 실제 전송 스모크는 PROBE run과 합성 pack으로 하고, GT-REAL 5건의 LLM 실행은 T-209에서 한다 ⑦ 테스트: 합성 run 폴더 e2e(네트워크 없음), LLM 결과가 판정을 바꾸지 않음, CLI 오류 처리(없는 폴더, 깨진 JUnit, 만료 artifact), DEC-034 적대 `source`에서 URL 없음 ⑧ 검증: ruff check·format, pytest 전체, 추가 줄 비밀 스캔. 허용 경로는 줄기 A 행(`src/qa_agent/{parsers,rules,evidence,report}/**` 등). 밖이 필요하면 STOP 하고 제안 ⑨ L3: 병합 전 P1 독립 검수(새 세션, Opus, 가드레일 중심)를 Main이 띄운다. AC-027 수동 확인은 오프라인 리포트로 오너가 한다 |

### P2 정답 데이터와 LLM 평가
| ID | 줄기 | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|---|
| T-201 | C | Collector + RawStore(GitHub REST: runs, attempts, jobs, artifacts, logs), 매니페스트, `verify-archive`, 백업 가져오기, **DiffSource·소스 조회 GitHub 구현**(읽기 전용) | AC-001~004 | T-101 | L2 | 백업과 같은 sha256으로 재수집 → **병합(PR #15, `33d89cd`)**. 후속 수정 FU-002·FU-003 |
| T-202 ✋ | C+U | lab fork 생성(승인), Actions 활성화, **주입 카탈로그**(`docs/planning/INJECTION_CATALOG.md`) 확정. **27건 중 9건은 다른 계열 에이전트가 독립 설계**(설계 요청서 `eval/injection_brief.md`에 fork 코드·분류별 할당량·카탈로그 형식만 담고 분석기 정보는 제외, 사용자가 해당 에이전트 세션을 실행해 결과를 전달, 실현 가능성만 검토, `authored_by` 기록) | DEC-010, DEC-016, DEC-023 | – | L2 | 카탈로그 27건(독립 9건, 할당량 충족), 설계 요청 원문, 해시. → **병합(PR #29, `c3d666a`)**. lab 저장소는 fork 대신 공개 복사본(DEC-023), 카탈로그 v0.3 27건(독립 9건), 실현 가능성 검토 VERIFICATION REV-010, 중복·분할 규칙 DEC-024. 해시: 카탈로그 `e51d8a26…`, 요청서 `3d5772bd…`, 독립 원문 `12b87f56…` |
| T-203 | C | 주입 배치 1: NOT_RUN·ENVIRONMENT (fork 브랜치, CI 실행, 수집) | – | T-202, T-201 | L1 | run 수집 완료 → **병합(PR #34, `bf962e5`)**. 8건(N01~N04, E01~E04) 모두 의도한 분류가 증적에 드러남(MATCH). lab PR #3~#10은 병합 없이 닫음. 기록 `eval/injection_runs.batch1.*` |
| T-204 | C | 주입 배치 2: PRODUCT·TEST | – | T-202, T-201 | L1 | run 수집 완료 → **병합(PR #39, `8334bce`)**. 16건 중 MATCH 14(독립 6건 모두 MATCH), PARTIAL 1(P04: 같은 원인 동반 실패 15건, 카탈로그 예상 3건), MISMATCH 1(P03: run success, 바꾼 함수를 지나는 테스트 없음). T04 JUnit은 vitest unhandled error도 testcase로 센다. 기록 `eval/injection_runs.batch2.*`. P03·P04 후속은 FU-007 |
| T-205 | C | 주입 배치 3: FLAKY (반복 실행) | – | T-202, T-201 | L1 | run 수집 완료 → **병합(PR #40, `9255c6e`)**. F01 실패 1/2, F02 2/6, F03 5/10 모두 MATCH. 전체 재실행은 GitHub이 마지막 attempt의 JUnit만 남겨 F02·F03은 앞선 attempt의 testcase 결과가 단계 로그에만 있고, 마지막 attempt가 실패다. 평가용 증적 run(실패→`--failed` 통과)은 FU-007. 기록 `eval/injection_runs.batch3.*` |
| T-206 ✋ | U | GT-REAL 라벨링(근거 링크) + **교차 에이전트 라벨 검토**(Codex·Antigravity, 분석기 출력은 보여주지 않음) | – | T-201, T-202 | L2 | 라벨 33건 검토 기록, 불일치 해소 후 동결 |
| T-207a | C | 평가 데이터셋 로더, **채점기**(지표, 라벨 해시 검사), 결과 저장 | AC-031, AC-032 | T-101 | L2 | 재채점 시 같은 값, 해시 불일치 거부 → **병합(PR #25, `7987db6`)**. 검수 REVISE → 재검수 REVISE → PASS(VERIFICATION REV-008). T-207b 실행기는 `eval/records.py` 계약(규칙 행은 outcome·pack_chars·suspected_files를 비움)을 따른다 |
| T-207b | E | 실행기(B1/B2/B3 × 반복), 원시 출력 저장 | AC-032 | T-112, T-207a | L2 | 가짜 Provider로 전 조건 실행 |
| T-208 ✋ | E+U | **모델 선택**: Sonnet·Opus 계열 후보별 릴리즈를 dev split에서 각 3회 실행하고 사전 등록 규칙(EVALUATION_PLAN §5-2)으로 1회 선택 → 선택한 모델로 dev split 프롬프트 튜닝(**Playground로 먼저 다듬고**, API 평가는 릴리즈 단위로만, 최대 2회. **튜닝 결과 프롬프트가 바뀔 때만 새 릴리즈**, 12/24까지 두 후보 릴리즈가 검수 완료되지 않으면 튜닝 0회로 확정, DEC-022) → **릴리즈 v1.0 동결**(튜닝 0회면 선택한 후보 릴리즈가 v1.0 역할) | AC-050 | T-207b, T-203~205, T-206 | L2 | 모델 비교 기록과 선택 근거, 튜닝 기록, 릴리즈 주소·모델 기록. **후보 결원 시(DEC-025)**: 시작 시점에 검수 통과한 Sonnet 릴리즈가 없으면 Opus(v0.2) 단일 후보로 진행, AC-050은 BLOCKED(외부)로 기록 |
| T-209 | E | test split + GT-REAL 실행, B0 수동 측정, 채점, VERIFICATION 결과 초안 | AC-033 | T-208 | **L3** | 결과표, 한계 기록, 배포 중지 확인 |

### P3 영속화와 이력 (줄기 D, 줄기 B 종료 후 시작)
| ID | 줄기 | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|---|
| T-301 ✋ | D | Docker 기동(사용자), PG 컨테이너·D 볼륨 승인, SQLAlchemy 모델, Alembic 최초 마이그레이션 | REQ-010 | T-002, T-101 | L3(DB) | `alembic upgrade head` 성공 **T-110 인계**: `analysis` 테이블에 `output_masked`, `output_mask_counts` 컬럼 |
| T-302 | D | 적재 리포지토리(upsert, run 단위 트랜잭션), `rebuild`. 파이프라인 연결(`analyze`→저장)은 T-112 이후 M이 배선 | AC-002, AC-028 | T-301 | L2 | 두 번 적재해도 행 수 같음 |
| T-303 | D | Comparator | AC-016~018 | T-302 | L2 | AC-016 정확히 1건 |
| T-304 | D | FastAPI 읽기 전용 API + OpenAPI 생성·`--check` | AC-029 | T-302 | L2 | 쓰기 메서드 405 |
| T-305 | D | `purge --run`(원본, 행, 리포트) | AC-038 | T-302 | L2 | 삭제 후 0건 |

### P4 화면과 마무리
| ID | 줄기 | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|---|
| T-401 | D | 웹 3화면(Jinja2) + 상태 처리 | AC-030 | T-304 | L1 | 스크린샷 3장 |
| T-402 | M | README(문제, 구조, 가드레일, 결과표, 실행 방법), 다이어그램, **be-myagent 없이 재생 모드로 돌아가는 데모 스크립트**(README에 녹화 응답이며 실시간 호출이 아님을 명시, 라이브 실행 방법은 별도 안내), gstack 비교 커밋 고정 | AC-048 | T-209, T-401, T-109b | L1 | 외부 독자 기준 검토, 키 없이 데모 재현 확인 |
| T-403 | M+R | 결과 문서 확정 + **독립 검수(새 세션)** | AC-033 | T-209 | L3 | 검수 PASS |
| T-404a ✋ | M | **자체 CI 품질 게이트**: `scripts/scan_repo.py`(PRIV-001 패턴 중 이메일(예약 도메인 제외)·토큰 형식·Windows 사용자 경로·전화번호 스캔, 허용 목록은 가드레일 합성 fixture 경로뿐), `pip-audit` 단계(**새 dev 의존성 도입은 사용자 승인**, `pyproject.toml`은 M만 수정), Actions를 커밋 SHA로 고정. **게이트 자체 검증**: 의도적 위반 브랜치(가짜 토큰, 취약 버전)에서 CI가 실패함을 확인하고 run 링크를 기록(병합하지 않음). 금지어 스캔은 목록을 저장소에 둘 수 없어 계속 로컬 절차로 한다 | AC-047, AC-044 | T-003 (언제든, 권장: MVP 이전) | L2 | 위반 브랜치 CI 실패 run, 정상 변경 통과 run, 스캐너 단위 테스트 |
| T-404 | M+R | 보안 점검(QUICK_START §3), 공개 전 비밀 스캔, 의존성 검사 | AC-043, AC-044 | T-403 | L3 | 차단 0건 |

### P5 MVP 이후 선택 작업 (MVP 100%에 포함되지 않음, 시작 전 별도 승인)
| ID | 줄기 | 목표 | REQ·AC | 선행 | L | 완료 조건 |
|---|---|---|---|---|---|---|
| T-405 ✋ | M (Opus 또는 Sonnet, 새 세션) | **CI 연동**: 워크플로 템플릿 `examples/ci/qa-triage.yml`을 만들고 승인된 lab fork에 적용한다. 트리거는 fork CI 워크플로의 `workflow_run`(conclusion=failure)이고, 단계는 도구 설치(커밋 SHA 고정) → 해당 run 수집 → LLM 없이 분석 → 리포트를 아티팩트와 job summary로 남김. 권한 `actions: read`·`contents: read`, 비밀 미사용, `pull_request_target`·PR 코멘트 미사용. 주입 브랜치로 push해 end-to-end를 3회 이상 재현하고 소요 시간을 기록 | AC-045, AC-046 | T-209, T-403, T-112, T-201, T-202 | L2 (권한 항목은 T-404 보안 점검 범위에 포함) | 주입 push → 자동 실행 → 리포트 아티팩트 생성, 로컬 재분석과 판정 동일, 권한·비밀 점검표 통과, 실행 기록(run 링크)과 측정 시간표를 VERIFICATION에 기록 |

- **LLM을 CI에서 쓰지 않는 이유**: CI에서 be-myagent를 호출하면 API 키를 저장소 비밀로 두고 로그를 CI 러너에서 외부로 보내야 한다. 입력 가드레일 통과 보장과 키 노출 범위를 따로 검증해야 해서 이 Task의 범위 밖이다(DEC-015). 필요하면 별도 Task와 승인으로 다룬다.
- **전제 확인(T-405 시작 시)**: CLI에 LLM 비활성 실행 경로가 있어야 한다(평가의 B1 조건과 같은 경로). 없으면 줄기 A 경로의 변경이므로 Main을 거쳐 별도 작은 PR로 먼저 병합한다.
- **표현 한계**: 이 연동은 주입한 결함을 대상으로 lab fork에서 검증한다. 자연 발생 장애나 장기 운영 경험이 아니다. 결과 문서에 그대로 적는다.

## 병렬 실행 묶음 (PLAYBOOK §6.1, 승인 2026-12-21, DEC-014)
기본 병렬 수는 코딩 세션 3개 이내다. 독립 검수 세션(R)은 읽기 전용이라 수에 넣지 않는다.

### 묶음 정의
| 묶음 | 줄기 | Task 순서 | 모델·모드 | 쓰기 허용 경로 | 시작 조건 |
|---|---|---|---|---|---|
| **G0-1** | – | T-101 | Sonnet · BUILD | `src/qa_agent/domain/**`, `src/qa_agent/cli.py`, `tests/unit/domain/**` | 지금 |
| **G0-2** | – | T-108a | **Opus** · BUILD | `src/qa_agent/llm/flow/**`, `tests/fixtures/packs/**`, `docs/engineering/DEPLOYMENT.md` | 지금(G0-1과 동시) |
| **A** 본 흐름 | A | T-103→T-102→T-104→T-105→T-107→T-111→T-112 | Sonnet · BUILD (T-112 검수는 Opus 새 세션) | `src/qa_agent/{parsers,rules,evidence,report}/**`, `tests/unit/{parsers,rules,evidence,report}/**`, `tests/fixtures/junit/**`, `config/policy*.toml` | G0 병합 후 |
| **B** 가드레일 | B | T-106→T-109a→T-110→T-109b | **Opus** · BUILD | `src/qa_agent/{guardrails,llm}/**`, `examples/replay/**`(단 `llm/flow/**`는 G0-2 병합 후 인수), `tests/unit/{guardrails,llm}/**`, `tests/fixtures/guardrails/**`, `config/sanitizer.toml` | G0 병합 후 |
| **C** 평가 준비 | C | T-201→T-207a→T-202(✋)→T-203~205 | Sonnet · BUILD | `src/qa_agent/{collect,eval}/**`, `eval/**`(라벨·카탈로그 산출물), `tests/unit/{collect,eval}/**`, `docs/planning/INJECTION_CATALOG.md` | G0 병합 후 |
| **E** 평가 실행 | E | T-207b→T-208(✋)→T-209 | **Opus** · BUILD (새 세션) | `src/qa_agent/eval/**`(줄기 C의 T-207a 병합 후 인수), `tests/unit/eval/**`, 실험 출력은 `data/**`(Git 제외) | **T-112 병합·독립 검수 PASS 후** |
| **D** 영속화·화면 | D | T-301(✋)→T-302→T-303→T-304→T-305→T-401 | Sonnet · BUILD | `src/qa_agent/{store,api,web}/**`, `alembic/**`, `docs/api/**`, `tests/unit/{store,api,web}/**` | **줄기 B의 L3 독립 검수 PASS 후**, Docker 기동 후 |
| **U** 사용자 | U | T-108(be-myagent), T-206(라벨), T-202 승인, 승인 처리 | – | be-myagent 콘솔, lab fork | G0-2 병합 후 T-108 |
| **P5** CI 연동 | T-405(✋) | T-405 | Opus 또는 Sonnet · BUILD (새 세션, MVP 이후) | `examples/ci/**`, `tests/unit/ci/**`, 승인된 lab fork의 `.github/workflows/qa-triage.yml` | **MVP 완료와 사용자 별도 승인 후** |
| **M2** 품질 게이트 | T-404a(✋) | T-404a | Sonnet · BUILD (새 세션, 의존성 승인 후) | `.github/workflows/ci.yml`, `scripts/**`, `tests/unit/scripts/**`(`pyproject.toml`은 M만) | 사용자 승인 후 언제든 |
| **M** Main | – | 병합, 문서(TASKS·CURRENT_STATE·DECISIONS·VERIFICATION), 통합 검증 | 이 세션 | `docs/**` | 상시 |
| **R** 검수 | – | P1(T-112), 줄기 B, T-209, T-403, T-404 | **Opus** · REVIEW(새 세션, 읽기 전용) | 승인된 검수 기록만 | 해당 Task 종료 시 |

### 모든 줄기 공통 규칙 (위임 입력)
1. **기준 SHA**: G0 병합 = PR #2(`d1c2e51`, T-101 계약 모델)와 PR #3(`c8a297a`, T-108a)이며, `domain` 계약은 이 시점부터 동결이다(G0 게이트: 54개 테스트와 ARCHITECTURE 대조 테스트 통과 확인). 줄기 시작 프롬프트와 worktree 명령은 `docs/engineering/STREAM_PROMPTS.md`. 줄기는 항상 최신 `main`에서 브랜치 `s-<줄기>/t-xxx-<설명>`을 딴다.
2. **작업 공간**: FOUNDATION B-2 절차대로 worktree와 venv를 만들고 **`qa_agent.__file__`이 자기 worktree를 가리키는지 확인**한 뒤에만 시작한다. 아니면 `STOP`.
3. **금지**
   - 다른 줄기의 쓰기 경로 수정
   - `pyproject.toml`·의존성 변경(목록 밖 패키지는 먼저 질문)
   - `src/qa_agent/domain/**` 변경(동결, 아래 계약 변경 절차)
   - `docs/**`의 TASKS·CURRENT_STATE·DECISIONS·VERIFICATION 편집
   - 후속 Task 임의 시작
   - `evidence-archive/`·SUT 쓰기
   - 비밀·개인정보 원문 출력
4. **계약 변경 절차**: 도메인 계약이 부족하면 줄기는 변경을 직접 하지 않고 "필요한 필드·이유·영향 줄기"를 보고에 적는다. M이 DECISIONS에 기록하고 `domain`만 별도 작은 PR로 병합한 뒤 줄기들이 `main`을 가져온다. **같은 줄기에서 계약 변경 요청이 2건 이상이면 직렬 전환을 검토**한다(DEC-014).
5. **Task 완료 보고(반환)**: Task ID, 변경 경로·diff 요약, 실행한 명령과 실제 결과, 미검증·차단, 범위 밖에서 발견한 문제. 판정 완료(PASS)를 스스로 선언하지 않는다.
6. **병합 절차**
   - 줄기는 Task 단위 PR을 올리고 자기 브랜치에서 `ruff`·`pytest` 통과와 커밋 전 개인정보·비밀 스캔을 마친다.
   - **M이 CI 통과를 확인하고 병합한 뒤, 병합된 `main`에서 전체 테스트를 다시 실행**한다(줄기의 보고를 신뢰하지 않고 직접 확인).
   - 개별 성공만으로 통합 PASS가 아니다(PLAYBOOK §6.1-5).
7. **공개 저장소 주의**: fixture에 실제 로그를 넣을 때는 합성 데이터인지 스캔하고, 사용자 경로·토큰·메일 패턴이 없어야 한다. 의심되면 커밋하지 않고 보고한다.
8. **세션 운영**: Task 하나가 끝나면 보고하고 종료한다. 다음 Task는 새 세션이 기본이며, 같은 Task의 국소 수정만 이어간다.

### 병합 충돌 방지 요약
- 줄기 간 접점은 두 가지뿐이다: ① `domain` 계약(동결), ② 영역별 `cli.py` 등록 이음새.
- 영역별 디렉터리와 테스트 디렉터리가 줄기별로 분리되어 있어 같은 파일을 수정하지 않는다.
- `pyproject.toml`과 `docs/`는 M만 수정한다.

### 병렬화 효과 측정(사실 기록용)
M이 VERIFICATION에 기록한다: 줄기별 소요 시간, 병합 충돌 수, 계약 변경 건수, 잘못된 import 경로 검출 건수, 줄기 보고와 M 재검증 결과의 불일치 건수. 측정하지 않은 단축 효과는 주장하지 않는다.

## 병합 후 후속 수정 (범위 확대가 아니라 병합된 Task의 결함 보완. 해당 줄기가 다음 Task를 시작할 때 먼저 처리)
| ID | 줄기 | 출처 | 내용 | 심각도 |
|---|---|---|---|---|
| FU-001 | B | T-106 REV-003 | ① 헤더를 튜플·리스트로 적은 형태(`[(b'authorization', b'token X')]`)에서 `token`·자체 방식 값이 남는다(Bearer·Basic은 BEARER 탐지기가 잡음). 따옴표로 감싼 authorization 키 뒤 `,` 구분자 허용 ② `Tel.010-…` 접두 미탐지 ③ `ruff format` 미적용 파일 3개 → **병합(PR #21, `779300e`, REV-006 PASS)**. 잔여 형태는 BL-004 | 경미 |
| FU-002 | C | T-201 REV-002 | importer가 artifact 이름을 디스크 목록(`iterdir`)에서, 만료 여부를 MANIFEST에 없는 `artifacts.log`에서 정한다. MANIFEST에 없는 파일이 끼면 AC-003의 만료 신호가 사라질 수 있다. 이름은 MANIFEST 항목에서 뽑고 만료는 "목록에 든 artifact 0개"를 기준으로 → **병합(PR #24, `5ca1bf4`, REV-007 PASS)** | 중간 |
| FU-003 | C | T-201 REV-002 | RawStore `put_many`와 collector의 artifact 이름 중복 검사가 대소문자를 구분한다. Windows에서 뒤 파일이 앞 파일을 덮어쓴다. `lower()` 기준으로 중복 거부(safe_zip과 같게) → **병합(PR #24, `5ca1bf4`, REV-007 PASS)** | 중간 |
| FU-004 | C | T-201 REV-002 | 경미 3건: 1차 rate limit에서 `x-ratelimit-reset` 무시(즉시 실패, 안전 쪽), import 시 다시 읽은 파일의 sha 재확인 없음, `evidence-archive` 쓰기 금지가 CLI에만 있음(라이브러리 직접 호출은 막지 않음) | 경미 |
| FU-005 | B | T-110 REV-011(범위 밖 X1) | 입력 가드레일: diff 삭제 줄처럼 `-` 바로 뒤에 오는 Git Bash 사용자 경로(`-/c/Users/<이름>/…`)가 마스킹되지 않는다(`+`·`-C:\Users`·`-/mnt/c/Users`는 마스킹됨). 원인은 `detectors.py`의 lookbehind에 `-`가 있음. `./c/Users/…`도 같다. DEC-021 원칙으로 처리. 가드레일 코드라 **L3 독립 검수** 필요. 줄기 B가 다음 Task 전에 먼저 처리 → **병합(PR #41, `37c2285`)**. L3 독립 검수 ASK(REV-013), 오너 결정으로 병합하고 S-1은 FU-006(DEC-028) | 중간 |
| FU-006 | B | FU-005 REV-013(ASK-1, S-1) | 입력 가드레일: Windows 사용자 경로의 이름 그룹이 같은 줄에 뒤따르는 비밀 키(`token=`, `password:`)나 다음 경로의 드라이브 문자를 삼켜 SECRET_KV·잔여 검사·출력 재검사가 값을 보지 못한다(`main`에서도 토큰 전송 재현, 기존 결함). 방향: 모든 탐지기를 원문에 돌려 구간 합집합 마스킹 + 이름이 드라이브 루트 앞에서 멈춤(DEC-028). nit N1~N3 포함. **L3 독립 검수**. 실제 데이터로 만든 pack의 외부 전송 전에 병합 → 구현 `0446cd8`(합집합 마스킹, 입력 3패스·출력 1패스, 이름이 드라이브 루트 앞에서 멈춤, URL userinfo 이메일 규칙). **L3 독립 검수 REVISE**(블로커 0, VERIFICATION REV-015): SF-1 이름 끝 한 글자 + `X$`/`X:` + 구분자가 남음(정지 루트를 사용자 경로 루트로 좁히는 수정 추천), nit N1·N2 테스트 보강. 오너 결정(2026-12-25, DEC-030): SF-1 수정, 출력 재검사 1패스 유지, BL-009는 FU-009. **REVISE 1회차 범위(수정 세션은 이 칸을 원본으로 한다)**: ① 먼저 `origin/main`(T-107 포함)을 `--no-ff`로 병합하고 합친 상태 테스트 확인 ② SF-1: 이름 정지 루트를 사용자 경로 루트(영숫자가 아닌 경계 뒤 `글자 + : 또는 $ + 구분자 + Users + 구분자`, 구분자는 `\` 1개 이상 또는 `/`, Users는 대소문자 무시)로 좁히고 `_DRIVE_ROOT_AHEAD`·`_NAME_WORD`도 같은 루트를 쓴다. 주석에 목적(다음 사용자 경로를 탐지기가 다시 보게 함, 그 밖의 루트는 이름에 포함 = 더 가림)을 적는다 ③ 정확 출력 테스트(합성 값): `C:\Users\Kim J$\Documents`, `/c/Users/Kim Q$/repo`, `C:\Users\Kim J:/x`는 이름 전체가 표지 안, `C:\Users\Fixture D:\tmp\x`는 `Fixture D`가 표지 안. 기존 `D:\Users\`·`d$\Users\`·구두점 뒤 루트 테스트는 그대로 통과 ④ N1: `postgresql://u1:<합성>@db.internal.example/app owner <합성>@corp.example` 입력 건수 `{URL_CREDENTIALS:1, EMAIL:1}`, 출력 ACCEPTED와 EMAIL 1건 ⑤ N2: `<합성>@corp-fixture.io/c/Users/<합성>+82 10 1234 5678` 건수 `{EMAIL:1, PHONE:1, WINDOWS_USER_PATH:1}` ⑥ 변이 확인: 좁힌 루트를 다시 넓힘(R09 역), EMAIL 제외를 창 안 아무 URL 매치로 넓힘(R02), 흡수 조건 `<=`(R10)가 모두 테스트에 잡힘 ⑦ 검증: ruff check·format(guardrails), pytest 전체, llm↔guardrails 순서 바꾼 실행, T-107 evidence 테스트, 추가 줄 비밀 스캔, 퍼징 재측정(FU-005 생성기 시드 20261223 2만 건: 계약 대상 이름 누출 0, 입력 차단 0 유지) ⑧ 보고에 REVISE 절, N3 정정(기존 코퍼스 97건), 마스킹 규칙 DEC 초안(REV-015 §16, 5번은 수정 후 문구) 반영. 허용 경로는 그대로(`src/qa_agent/guardrails/**`, `tests/unit/guardrails/**`, `tests/fixtures/guardrails/**`, main 병합 결과 제외), `config/sanitizer.toml`·pyproject 변경 금지. **T-107 인계**: 여러 줄 탐지기를 넣으면 PackBuilder 창 경계에서 잘린 조각(머리·꼬리 없음)도 탐지되는지 시험하고, 안 되면 창 선택 전에 전체 로그·파일을 마스킹한다. key=value 탐지기나 `sanitize_pack` 구조를 바꾸면 T-107 `test_b2_*`를 다시 돌린다(`sanitize_pack`은 문자열 단위 유지). `2c0f254`·`a3c9fbf` 임시 merge에서는 통과. → **REVISE 1회차** `f661bbc`(main 병합)·`9d17372`(SF-1, N1·N2 테스트), 새 세션 재검수 **PASS**(REV-016, nit 4) → **병합(PR #47, `83fd320`)**. 마스킹 합성 규칙은 DEC-031. 후속: N-1 등은 BL-010, N-2·N-3은 FU-009 | 높음 |
| FU-007 | C | T-204·T-205 | 주입 후속(오너 승인 2026-12-23): ① P03 재설계·재주입(오너 설계분, 실제 테스트가 지나는 경로, lab `inj/INJ-P03-v2`) ② P04 예상 실패를 실측 15건으로 갱신(재주입 없음) ③ F02·F03 평가용 증적 run(같은 커밋 새 run에서 `--failed` 재실행으로 실패→통과, 모든 attempt JUnit 보존. 기존 run은 비율 측정 기록) ④ 카탈로그 v0.4 → **병합(PR #43, `514e9ad`)**. P03 v2 MATCH(lab PR #30, run 51320933198, 예측한 2개 테스트만 실패), P04 예상 실패 15건 반영, F02 run 51321541592(attempt 1 실패·2 통과)·F03 run 51321031506(attempt 1~3 실패·4 통과), 카탈로그 v0.4. 두 run의 최종 결론이 success이므로 T-206의 `ci_conclusion` 라벨은 attempt별 결과로 정의한다. EVALUATION_PLAN §2에 증적 run과 비율 측정 run의 구분을 적는 것을 제안(오너 확인) | 중간 |
| FU-008 | A | T-107 REV-014 | PackBuilder 후속(L1): ① `step_logs`가 캐럿 표기 ANSI(`^[[31m`)를 지우지 않아 log 근거의 경로가 인정되지 않을 수 있다 ② 테스트 보강: 자르기 정보량 단정(`SOURCE_PASSES = 0` 변이 생존, N-14), 긴 `check.file`의 고정 형식 경로(N-15), 길이 조건 변이가 멈춤 대신 실패로 드러나게 스파이 범위 조정(N-16) ③ 종료 전제(문자열 단위 마스킹) 주석과 선택 하드 상한(N-13) | 낮음 |
| FU-009 | B | FU-006 REV-015 Q-2(BL-009), DEC-030 | 입력·출력 가드레일: SECRET_KV bare 값이 공백 없이 이어지는 다음 비밀 키를 삼키고, 그 키의 값이 따옴표나 공백 뒤에 오면 남는다(`password=<A>.token: "<B>"`, `API_KEY=<A>)token='<B>'`, `user=bob\|password=<A>\|token="<B> x"`에서 `<B>` 남음). 기존 결함이며 `main`과 FU-006 결과가 같다. 방향(검수 제안): bare 값은 뒤따르는 `<키 토큰><비밀 키워드…>[:=]` 앞에서 멈춘다. 같은 탐지기 파일이라 FU-006 병합 뒤 시작(시작은 오너 승인). **L3 독립 검수**. 실제 데이터 pack 외부 전송 전에 병합(DEC-030 4번). **FU-006 재검수 인계(REV-016)**: N-2 `X$\User\` 사례 테스트 1건(변이 `users?`가 잡혀야 함), N-3(선택) `_USER_ROOT` 글자를 `(?i:[a-z])`로 맞춤. **시작(오너 승인 2026-12-25). 작업 범위(수정 세션은 이 칸을 원본으로 한다)**: ① 브랜치 `s-b/fu-009-secretkv-bare`(origin/main `5508593` 이상에서 새로) ② 테스트 먼저: 재현 5형(`password=<A>.token: "<B>"`, `API_KEY=<A>)token='<B>'`, `user=bob\|password=<A>\|token="<B> x"`, `password=<A>.token="<B>"`, `password=<A>-token: "<B>"`, 합성 값)을 코퍼스·input_gate(전송 본문에 값 없음)·validate_output(값이 저장되지 않음)에 넣고 수정 전 코드에서 실패하는지 확인 ③ 수정 방향: SECRET_KV bare 값은 뒤따르는 `<키 경계><비밀 키워드가 든 키>` + `[:=]` 앞에서 멈춘다. 키 정의는 이 탐지기의 키 규칙(lookbehind 경계, `_SECRET_KEY_WORDS`)과 같게 한다. 더 나은 설계가 있으면 같은 측정표로 비교해 보고한다 ④ 반례 측정: 값 안에 키워드나 `=`가 든 경우(`password=ab.tokenizer`, `token=a.secret=b`, `api_key=https://h/x?token=y`, base64 `=` 채움, JWT)에서 값 일부가 표지 밖에 남는지, 남으면 무엇이 남는지 표로 보고. 바뀌는 쪽은 더 가리는 방향이어야 한다(DEC-021) ⑤ 기존 코퍼스·테스트 기대는 유지한다. 바뀌면 사례별 이유를 적고 더 가리는 방향만 허용한다 ⑥ FU-006 인계(REV-016): N-2 `X$\User\` 사례 테스트(변이 `users?`가 잡혀야 함), N-3 `_USER_ROOT` 글자를 `(?i:[a-z])`로 맞춤 ⑦ 성능: 12,000자 최악 입력과 키워드 반복 적대 입력에서 선형 유지(테스트 한도 2.0초, possessive·lookahead 역추적 확인) ⑧ 검증: ruff check·format(guardrails), pytest 전체, llm↔guardrails 순서 바꾼 실행, evidence 테스트, 변이(새 정지 규칙 제거·키 경계 변경 등), 퍼징(FU-005 생성기 시드 20261223·독립 생성기 시드 9119 각 2만 건: 비밀값 누출 감소, 이름 누출·입력 차단은 늘지 않음), 추가 줄 비밀 스캔 ⑨ 보고와 DEC 초안(bare 값 정지 규칙, 남는 한계). 허용 경로 `src/qa_agent/guardrails/**`, `tests/unit/guardrails/**`, `tests/fixtures/guardrails/**`. `config/sanitizer.toml`·pyproject 변경 금지. 병합 전 새 세션 L3 독립 검수 → 구현 `6027a3a`(설계 U: 기존 SECRET_KV 패턴은 그대로 두고, 뒤따르는 비밀 키 앞에서 멈추는 같은 규칙의 두 번째 패턴을 더함, 표지 라벨은 키가 아님). ③ 문구 그대로의 설계는 재현 3형을 못 고치고 값 일부를 남김을 같은 측정표로 확인했고, 검수가 Main 해석으로 수용했다(ASK 불필요). **L3 독립 검수 REVISE**(블로커 0, should-fix 2, REV-017). **REVISE 1회차 범위(Main 결정 2026-12-26, 수정 세션은 이 칸을 원본으로 한다)**: ① 같은 브랜치 `6027a3a`에서 이어서 ② SF-1: `FU009_MORE_FORMS`에 검수 9형(변이 F08·R01·R05·R08·R10을 잡는 형태, 기대 출력은 검수 보고 부록 A)을 더하고 각 형태에서 합성 값이 결과에 없음을 확인, 출력 쪽 R01 1형 ③ SF-2: `Detector.extra` 주석과 정지 패턴 주석의 "덜 가리지 않음"을 "한 패스 안에서"로 좁힘(2패스부터는 보장하지 않음, 표지 연쇄는 DEC-031 한계). extra 탐지가 기존 탐지를 품으면 잔여 2건임을 주석에 적음(N-2) ④ N-1 채택: 라벨 제외를 표지 모양(`[MASKED:` + 대문자·`_` + `]`)일 때만으로 좁히고, 회피 테스트 1건(`password=<A>[MASKED:token: "<B>"`에서 `<B>` 없음). 기존 라벨 테스트는 그대로 통과 ⑤ 검증: ruff check·format(guardrails), pytest 전체, llm↔guardrails 순서 바꾼 실행, evidence, 변이 F08·R01·R05·R08·R10 검출과 기존 F01~F16 유지, 새 9형이 수정 전 src(`a34ac42`)에서 실패, 퍼징 재측정(N-1 정규식 변경: FU-005 생성기 시드 20261223·독립 생성기 시드 9119, 비밀 누출·입력 차단·출력 거부가 늘지 않음), 성능(12,000자 최악, 한도 2.0초), 추가 줄 스캔 ⑥ 보고 REVISE 절과 DEC-032 초안(검수 보고 §7 수정안: F08 동치 삭제, 1패스 상위집합 문구, 건수 서술). 허용 경로·금지는 위와 같다. → **REVISE 1회차** `ef2b29b`(SF-1 테스트 9형 + 출력 1형, SF-2·N-2 주석, N-1 표지 모양 제외). 새 세션 L3 재검수 **PASS**(REV-018, nit 5) → **병합(PR #51, `94dd1a5`)**. 정지 규칙은 DEC-032. 후속: REV-018 N-1·N-2 테스트와 N-4 주석은 BL-011 착수 때 넣는다(→ FU-010) | 높음 |
| FU-010 | B | BL-011(FU-009 REV-017 §8), REV-018 N-1·N-2·N-4, DEC-033 | 입력·출력 가드레일: GitHub 토큰·JWT·API 토큰 탐지기의 앞 경계 `_NOT_TOKEN_CHAR`(`(?<![A-Za-z0-9_-])`)가 `-`·`_` 바로 뒤의 토큰을 탐지하지 않는다(`x-ghp_<36자>`, `run -ghp_<36자>`, `x_ghp_<36자>`, 기존 결함, 퍼징에서 남은 비밀 누출의 주 형태). **시작(오너 승인 2026-12-26). 작업 범위(수정 세션은 이 칸을 원본으로 한다)**: ① 브랜치 `s-b/fu-010-token-boundary`(origin/main에서 새로) ② 테스트 먼저: `-`·`_`·`--`·`=-` 뒤의 GitHub 토큰(`gh[pousr]_`, `github_pat_`), JWT, `_API_TOKEN`이 쓰는 경계 형태(합성 값)를 코퍼스·input_gate(전송 본문에 값 없음)·validate_output(값이 저장되지 않음)에 넣고 수정 전 코드에서 실패하는지 확인 ③ 수정 방향: 토큰 접두(`ghp_`·`github_pat_`·`eyJ` 등) 앞 경계는 영숫자만 막는다. 탐지기마다 필요한 경계를 따로 정하고 근거를 주석에 적는다. 더 나은 설계가 있으면 같은 측정표로 비교해 보고한다 ④ 반례 측정: 식별자 안의 접두(`test_ghp_case`, `x-eyJ` 짧은 값, base64 조각, URL 경로), 기존 SECRET_KV·URL_CREDENTIALS 탐지와 겹치는 경우. 오탐 증가와 출력 거부 변화를 표로 보고하고, 바뀌는 쪽은 더 가리는 방향이어야 한다(DEC-021) ⑤ 기존 코퍼스·테스트 기대 유지(바뀌면 사례별 이유, 더 가리는 방향만) ⑥ REV-018 인계: N-1 테스트(`password=<A>|headers[TOKEN]: <B>`, `password=<A>.env[API_KEY]: "<B>"`, `[MASKED:Token]:`·`[MASKED:TOKEN1]:`·`MASKED:TOKEN]:` 3형, 변이 N1c·N1d·N1e·N1f가 잡혀야 함), N-2 성능 입력(`password=x[MASKED:` + `A`×11982, 중첩 수량자 변이 N1x가 잡혀야 함), N-4 `Detector.extra` 주석 잔여 건수 정정. 선택 N-5 2형 ⑦ 성능: 12,000자 최악과 `-`·`_` 반복 적대 입력에서 선형 유지(한도 2.0초) ⑧ 검증: ruff check·format(guardrails), pytest 전체, llm↔guardrails 순서 바꾼 실행, evidence, 변이(경계 되돌림 등), 퍼징(FU-005 생성기 시드 20261223·독립 생성기 시드 9119 각 2만 건: 비밀 누출 감소, 이름 누출·입력 차단·출력 거부는 늘지 않음), 추가 줄 비밀 스캔 ⑨ 보고와 DEC 초안. 허용 경로 `src/qa_agent/guardrails/**`, `tests/unit/guardrails/**`, `tests/fixtures/guardrails/**`. `config/sanitizer.toml`·pyproject 변경 금지. **L3**, 병합 전 새 세션 독립 검수. 병합 전에는 실제 데이터 pack을 외부로 보내지 않는다(DEC-033) **병합(2026-12-26)**: 구현 `1ed532d` → 독립 검수 REV-021 PASS(nit 5). PR #59 병합 `9d48913`(PR CI `51831530782` success). `main`에서 ruff 통과, pytest **2671 passed**, push CI `51831727724` success. ⑧ "출력 거부는 늘지 않음"은 Main 판정 A로 해석했다(새로 찾은 토큰 때문에 늘어난 출력 1패스 거부 = 실패 닫힘, DEC-036 5번, 검수 확인). 실제 데이터 pack 외부 전송 조건(DEC-033 2번) 충족. 후속은 BL-015~019 | 높음 |

## 백로그 (아직 Task가 아닌 메모, MVP 범위 동결 중에는 여기에만 모은다)
| ID | 내용 | 시점 | 비고 |
|---|---|---|---|
| BL-001 | **(생성 완료 2026-12-21)** **12,000자짜리 합성 pack 만들기**: `tests/fixtures/packs/pack-01-product-defect.json`에 합성 로그 문장을 덧붙여 약 12,000자로 만든다. 저장 위치는 Git 제외 경로 `data/spike/`이며 실제 로그나 개인정보는 쓰지 않는다. 이 pack을 Playground 입력란에 붙여넣어 **채팅 입력 길이 한도**(잘림, 거부, 길이 오류)를 확인한다 | T-108 스파이크의 6단계 직후, 실제 시험 직전에 M이 생성 | 근거: DevTrace의 같은 빌더 기록에는 채팅 입력 길이 시험이 없다(지시문 필드는 15,191자를 받았고, 도구 응답 6,000자 한도는 도구 카드가 없는 이 프로젝트에 해당하지 않는다). 결과는 DEPLOYMENT 스파이크 SP-8로 기록한다. 생성물: `data/spike/pack-06-large-12000.json`(11,933자, EvidencePack 모델 검증 통과). pack-01에 합성 로그 발췌 E5~E9를 덧붙였고 마지막 줄에 `END-OF-SYNTHETIC-LOG marker=ZZ-END-0001` 표식이 있다 |
| BL-002 | **(완료 2026-12-23)** **DEPLOYMENT 갱신**: T-108 결과(SP-1~8, 키 설정, 함수 수정)를 DEPLOYMENT 10-1에 반영했다 | – | 남은 미확인: 생성 화면 실제 항목, 첨부 형식 제한의 문서화(Playground 관찰만 있음). Stringify 출력은 JSON 코드 펜스로 확정되어 Parser 템플릿 대안은 필요 없다 |
| BL-003 | **가드레일 카드 문서 확인**: be-myagent 빌더에 있는 가드레일 카드의 동작을 문서로 확인한다(입력·출력 검사 방식, 차단 시 응답 형태, 우리 로컬 가드레일과의 중복 여부). 지금 플로우에는 넣지 않았다 | MVP 이후 또는 T-108 후반에 여유가 있을 때 | 근거: 카드 동작이 문서에 없어 효과를 판단할 수 없다. 로컬 가드레일(AC-034~037, AC-023~024, AC-036, AC-041)이 기준선이며 이 카드가 있어도 대체하지 않는다. 플로우를 바꾸면 새 릴리즈와 검수가 필요하다 |
| BL-004 | **FU-001 잔여 형태**: 유니코드 따옴표(`“authorization”, “token X”`), 백틱, `;`로 구분한 authorization 쌍과, 값 문자열 안에 줄바꿈이 든 형태에서는 `token`·자체 방식 값이 남는다(Bearer·Basic은 BEARER 탐지기가 잡음) | MVP 이후. 실제 CI 로그에서 나타나면 앞당긴다 | 출처 REV-006. DEC-021의 "경계가 애매하면 더 가린다" 원칙으로 처리 |
| BL-005 | **마스킹 표지 위장**: `MARKER_RE`(`\[MASKED:[A-Z_]+\]`)가 알려진 탐지기 라벨이 아닌 값도 표지로 인정한다. 대문자와 `_`로만 된 비밀값을 `[MASKED:<값>]`으로 쓰면 입력·출력 모두 이미 가린 값으로 보고 넘어간다 | MVP 이후. DetectorKind 라벨로만 제한 | 출처 REV-011(X2). 이런 형태의 비밀값은 드물다. FU-009 정지 패턴의 라벨 제외도 표지 모양을 본다(REV-017 N-1). 진짜 표지 모양 뒤의 키(`[MASKED:TOKEN]:`)는 정지 규칙이 적용되지 않는다 |
| BL-006 | **NOT_RUN 규칙 분류와 원인 없는 BLOCKED run**: 실패 job이 정책에 없는 run(46344944384)과 실패 step이 없는 NOT_RUN 계열(N01·N03 형태)은 클러스터가 0개라 규칙도 LLM도 원인을 다루지 않는다. ARCHITECTURE의 "flaky·env·not-run" 중 not-run 규칙 분류는 AC에 없어 T-105에서 만들지 않았다 | MVP 이후. 평가에서 NOT_RUN 사례의 리포트가 비면 앞당긴다 | 출처 REV-012(N6) |
| BL-007 | **Windows 사용자 경로 잔여 형태**(FU-005 검수 REV-013, 원래부터 있던 한계): `/cygdrive/c/Users/<이름>`, diff 헤더 `a/c/Users/…`·`b/c/Users/…`(저장소 경로와 구분 불가, 반례로 유지 중), URL 인코딩 구분자(`C%3A%5CUsers%5C…`), JSON `\/` 이스케이프, 이중 구분자(`/c//Users//`, `C://Users//`) | MVP 이후 | 실제 데이터(SUT·evidence-archive)에는 Windows 사용자 경로 0건. 처리할 때는 가드레일 L3 독립 검수. REV-016에서 `X://Users//`·`X:\/Users\/` 미탐지를 재확인했다(FU-006 전후 같음) |
| BL-008 | **PackBuilder 기록만 한 한계**(T-107 REV-014): vitest·playwright classname 경로면 비테스트 파일도 test_source가 됨(N-4), 단독 CR 줄 번호 어긋남(N-7), ESC 없는 SGR 잔재 제거가 diff·코드에도 적용됨(N-8), soft cap이 창 앞부분을 남겨 실패 줄이 빠질 수 있음(N-10), test file·diff 경로의 양방향 문자(N-11), 글자 그대로 `[TRUNCATED]`인 마지막 줄의 범위(N-12), `_search_term`이 정리 전 이름을 써서 제어 문자 이름의 근거가 빔 | MVP 이후 | 모두 안전 문제 아님(근거 품질). 실제 보관본에서 해당 사례 0 |
| BL-009 | **SECRET_KV bare 값 삼킴**(FU-006 검수 REV-015 Q-2, 기존 결함): bare 값이 공백 없이 이어지는 다음 비밀 키를 삼키고, 그 키의 값이 따옴표나 공백 뒤에 오면 남는다(`password=<A>.token: "<B>"`, `user=bob\|password=<A>\|token="<B> x"`). `main`과 FU-006 결과 같음 | **FU-009로 승격** | 오너 승인 2026-12-25(DEC-030): FU-009(L3, 줄기 B, FU-006 병합 뒤), 실제 데이터 pack 외부 전송 조건에 포함. FU-006 병합을 막지 않음 |
| BL-010 | **사용자 이름 64자 상한·세 단어 방식 한계**(FU-006 재검수 REV-016 N-1·O-2·O-3, `main`과 같음) 이름의 구분자를 찾는 64자 범위가 이름 뒤 공백과 비사용자 드라이브 글자도 센다. 정렬 공백 뒤의 비사용자 루트가 64자 밖에 있으면 세 단어 방식으로 넘어간다. 그러면 4단어 이상 이름은 넷째 단어부터, NBSP로 나뉜 이름은 둘째 단어부터 남는다. 세 단어 방식은 ASCII 공백만 단어 구분으로 본다. 64자 경계는 테스트로 고정돼 있지 않다. | MVP 이후 | DEC-031 알려진 한계. 처리 방향: NBSP·전각 공백을 단어 구분으로 보기, 정렬 공백을 상한에서 빼기, 64 경계 테스트. 가드레일 L3 독립 검수. 실제 데이터에는 Windows 사용자 경로 0건 |
| BL-011 | **토큰 앞 경계 `-`·`_`**(FU-009 검수 REV-017, `main`과 같음): `_NOT_TOKEN_CHAR`가 `-`·`_` 바로 뒤의 토큰을 탐지하지 않는다(`x-ghp_<36자>`, `run -ghp_<36자>`, `x_ghp_<36자>`. JWT·API_TOKEN도 같은 경계). 퍼징에서 남은 비밀 누출의 주 형태 | **FU-010으로 승격**(오너 승인 2026-12-26, DEC-033) → **완료**(PR #59, REV-021, DEC-036) | 처리 방향: 토큰 접두(`ghp_` 등) 앞은 영숫자만 막는다. 가드레일 L3 독립 검수. 착수 때 REV-018 N-1·N-2 테스트(대문자 괄호 키 `password=<A>|headers[TOKEN]: <B>`, `[MASKED:` + 대문자 열 성능 입력)와 `Detector.extra` 주석 잔여 건수 정정(N-4)을 함께 넣는다 |
| BL-012 | **SECRET_KV 값 형태 잔여**(FU-009 검수 REV-017, BL-004 계열, FU-009 전후 같음): 짝이 맞지 않는 따옴표로 다음 키가 앞 따옴표 값 안에 들어감(`password="<A> token": "<B>"`), 구분자 겹침(`token=="<B>"`), 빈 따옴표 뒤 값(`token=""<B>`, `token=''<B>`), 앞에 표지가 아닌 `[MASKED:`가 붙은 같은 형태(REV-018 N-3) | MVP 이후 | 처리 방향: 빈 따옴표 값 뒤 같은 토큰을 값으로 보기, 겹친 구분자를 하나로 보기. 가드레일 L3 |
| BL-013 | **리포트 표시 nit**(T-111 재검수 REV-020 nit-2·nit-3): `report/text.py` 모듈 docstring의 "한 줄 약 600자"는 백틱 값에서 맞지 않는다(펜스 포함 약 1,800자, DEC-035 5번). 컷이 CRLF 사이에 떨어지면 `(+N자 생략)`의 N이 1 작다 | MVP 이후 | 문구·계수만, 구조·안전 영향 없음 |
| BL-014 | **`rules`→`parsers` 의존**(T-111 재검수 REV-020 범위 밖 기록): `rules/judge.py`가 `qa_agent.parsers`를 import해 순수 로직이 어댑터를 적재한다. ARCHITECTURE 의존 방향과 맞지 않고 기록된 예외가 없다. LLM·guardrails·collect는 적재되지 않는다 | T-112 | T-112 역방향 import 검사 때 허용 예외로 기록하거나 파서 호출을 어댑터 쪽으로 옮긴다 |
| BL-015 | **영숫자 바로 뒤 토큰 접두**(FU-010 검수 REV-021, 설계상 미검출): `tokenghp_…`, `9eyJ…`처럼 영숫자 바로 뒤 접두는 토큰으로 보지 않는다. 키워드 키 뒤 `=`·`:`면 SECRET_KV가 가린다 | MVP 이후 | 처리 방향: 비밀 키워드 바로 뒤 접두만 허용하는 등. 가드레일 L3 |
| BL-016 | **토큰 오탐**(FU-010 검수 REV-021): kebab·snake 안의 `-sk-`/`_sk-` + 20자 이상(pytest 파라미터 id, CSS 클래스, k8s pod 이름), `-eyJ` 3구간, URL 경로 `x_ghp_` + 30자, `_AKIA` + 16자. 뒤에 `:`·`=`·사용자 경로가 오면 비밀 없는 답도 출력 거부 | T-112 관찰 | 근거 훼손이나 출력 거부가 보이면 `sk-` 본문 조건(숫자·대문자 요구 등)을 측정표로 비교한다. 가드레일 L3 |
| BL-017 | **시작 경계 글자·JWT extra 탐색 테스트**(FU-010 검수 REV-021 N-1·N-2·N-3): `_TOKEN_START`에 구두점 하나를 더 막는 변이 22종이 테스트를 통과한다(`config.ghp_…` 등, 현재 코드는 맞음). JWT extra 변이 M1(greedy)·M3(lookahead `ey`) 생존. GitHub·API 선형 근거 주석이 고정 길이 본문에서 부정확 | 다음 가드레일 L3 Task | 검수 보고 부록 A 테스트(시작 문자 33종 × GitHub·API × 2패스, JWT 2형)를 넣는다. 검수자가 저장소 밖에서 `1ed532d` 통과와 변이 검출을 확인했다 |
| BL-018 | **CI 작업 시간 한도**(FU-010 검수 REV-021 N-4): 워크플로에 `timeout-minutes`가 없어 지수 시간 정규식 회귀가 기본 360분 동안 매달린다 | MVP 이후 | 워크플로 변경이라 별도 승인 후 작은 PR |
| BL-019 | **기존 토큰 본문 한계**(DEC-036 남는 한계, 수정 전과 같음): `<JWT>-<JWT>`에서 다음 JWT의 payload·서명, JWT 창 뒤 run, 고정 길이 본문(`AKIA` 16자, `AIza` 35자) 뒤 이어진 토큰 글자, 좁은 앞 대안 뒤 꼬리(`xoxb-sk-…_x`)가 남는다 | MVP 이후 | 실제 로그에서 나오면 연다. 가드레일 L3 |
| BL-020 | **출력 가드레일 JSON 중복 키**(T-109b 검수 REV-022 SF-1 범위 밖): `validate_output`이 중복 키를 받아 마지막 값만 검사한다. 저장되는 `output`은 마지막 값이라 안전하지만, 원문을 따로 보존하는 경로는 앞 값을 남길 수 있다(T-109b CLI는 REVISE에서 막음) | 다음 가드레일 L3 Task | 중복 키를 `PROVIDER_INVALID`로 거부하는 안을 측정(T-108 실제 응답 영향)과 함께 결정. 가드레일 L3 |
| BL-021 | **2xx 응답 본문 상한**(T-109b 검수 REV-022 N-7, 기존 코드): `bemyagent.py`가 2xx 본문을 전부 읽은 뒤 `MAX_BODY_BYTES`를 확인한다 | MVP 이후 | 오류 본문처럼 상한을 두고 스트림으로 읽는다 |

## 위험 표
| 위험 | 영향 | 대응 |
|---|---|---|
| 12/31까지 P2 미완료 (목표 12/26, 한계 12/31) | 무료 기간 안에 LLM 평가를 못 함 | DEC-012. 밀리면 반복 3회 → 2회, dev 튜닝 2회 → 1회로 줄이고 공개. 2027년 요금 확인 |
| **프롬프트 한 줄 수정 = 새 릴리즈 = 운영자 검수(가정 약 30분, 실측 하루 이상)** | 튜닝 반복이 느림, 릴리즈가 늦으면 LLM 평가 전체가 밀림 | Playground로 먼저 다듬고 API 평가는 릴리즈 단위로만, 튜닝 최대 2회(T-208). 릴리즈 수 최소화와 날짜별 기준은 DEC-022 |
| **릴리즈 검수가 끝나지 않음(외부 의존)** | T-108 스파이크, T-109b 실제 호출, T-208, T-209가 멈춤 | DEC-022: 후보 릴리즈 동시 신청, 12/24 튜닝 0회 확정·줄기 D 앞당김, 12/29 LLM 평가를 BLOCKED로 기록하고 MVP 마감, 12/30이 무료 기간 내 평가의 사실상 마지막 승인일 |
| 세션 제한(키당 동시 2개, 6분 규칙) | 평가 처리 시간 증가 | T-108 실측 → `session_id` 재사용이나 호출 간격으로 조정. **호출은 세션 동시성 1로 직렬화** |
| **worktree에서 메인 폴더 코드를 테스트(잘못된 대상 통과)** | 통과했지만 검증 대상이 틀림 | FOUNDATION B-2의 `qa_agent.__file__` 확인을 시작 게이트로 둠. 줄기마다 별도 venv, 전이 의존성은 제약 파일로 일치 |
| 계약 드리프트·병합 충돌 | 통합 지연 | G0에서 계약 동결, 경로 소유, 계약 변경은 M만 병합, 2건 이상이면 직렬 전환(DEC-014) |
| 사용자 승인·직접 작업 대기가 병목 | 줄기가 놀게 됨 | 승인 항목을 묶어서 한 번에 요청, 사용자 직접 Task(T-108, T-206)를 가능한 한 먼저 시작 |
| 줄기 보고 오류(자기 평가) | 잘못된 완료 | M 재검증, L3는 새 세션 독립 검수 |
| 실패 표본 부족, 편향 | 결과의 일반화 불가 | EVALUATION_PLAN §6 |
| Docker 데몬 미기동(2026-12-21 확인) | 줄기 D 지연 | 줄기 D는 B 종료 후 시작. 그때까지 사용자가 Docker 기동 |
| 운영자 제공 모델 변경 | 평가 재현성 | 같은 시간대 실행, 모델명 기록 |
| 범위 팽창(브라우저 에이전트, 자동 수정) | 일정 | P0 동결, 변경은 DECISIONS와 승인 거침 |

## 테스트 ID 규칙 / 완료 조건 / 회귀
- `TST-<영역>-<번호>`. 영역: PAR, JDG, CLS, GRD(가드레일), PCK, LLM, VAL, RPT, COL, RAW, CMP, DB, API, WEB, EVL, SEC
- 모든 Task 공통 완료 조건
  - [ ] 연결 AC 충족 + 실행한 명령과 실제 결과 기록
  - [ ] 전체 `pytest` 회귀 통과, `ruff` 통과(**병합된 main에서 M이 재실행**)
  - [ ] L3이면 새 세션 독립 검수
  - [ ] 미검증 항목을 명시
  - [ ] CI에서 예상치 못한 skip이 없음(필수 테스트는 skip으로 대체하지 않음)

## 기준 커밋 / 상태 / 증거
- 기준: `main` 05745b5(T-002·T-003 병합). T-001~T-003 DONE. 줄기 첫 Task 병합 후 `main` 60a8865(T-103·T-106·T-201). 이후 상태는 CURRENT_STATE 참조.

## 실행 게이트 및 소스 관리
- 브랜치 전략: `main`, 문서 변경은 `docs/*`, 줄기는 `s-<a|b|c|d>/t-xxx-<설명>`. 커밋·푸시·병합 권한은 CURRENT_STATE의 승인 기록을 따른다.
- 개발 순서: G0 계약 고정 → 병렬 줄기(A·B·C) → 통합(T-112) → 평가 → DB·API·화면(D) (DEC-012, DEC-014)

## Task별 보안 게이트
- T-106, T-109a, T-110: SECURITY S3·S7, L3 독립 검수 필수
- T-108: API 키를 환경변수로만 다루고 키 범위를 확인한다(SEC-004·005 체크리스트). 측정 입력은 합성 샘플만
- T-102: 공개 저장소에 들어가는 fixture는 개인정보·비밀 스캔 후 커밋
- T-301: S6
- T-404: S2, S8

## GitHub 연계
- QA Agent 저장소: https://github.com/MyungjuKim0524/qa-failure-triage
- lab 저장소: https://github.com/MyungjuKim0524/AcademyMessageManager-lab (공개, SUT `9170637` 복사본, fork 아님, DEC-023). 주입은 lab `main` 대상 PR로 CI를 돌리고 병합하지 않는다. lab `main`은 `9170637` 위에 Dependabot 설정 삭제 커밋 `7b9beaa` 하나가 더 있다(CI job은 그대로). 주입 브랜치는 `7b9beaa`에서 딴다.
