# 현재 상태

상태: **후속 완료(2026-12-31, FU-016 DONE PR #114 · BL-018 PR #115 · FU-018 DONE PR #117 · T-303 Q02 Comparator DONE PR #116 `main` 병합 · INJ-N03 실데이터 비교 MEAS-007)**. DEC-048 MVP 마감(2026-12-28, REV-039 PASS) 이후 오너 승인(DEC-050)으로 Q01a(`FU-016`, 읽기 시 증적 해시 검증, L3)를 REV-040 PASS·push CI `52824454898`·오너 확인 후 PR #114로, BL-018·BL-041을 PR #115로, `FU-018`(BL-034 PEM 개인키 마스킹, DEC-052, L3)을 REV-050→REV-051 PASS·push CI `52909884882`·오너 확인 후 PR #117로 `main`에 병합했다(DONE). 이어 오너 결정(DEC-051: D0·D3~D7)으로 Q02(`T-303` Comparator, L2 + 독립 검수)를 브랜치 `s-a/t-303-comparator`(`origin/main` `665800d` 위로 rebase)에서 구현·검증했고, REV-041 REVISE → 1회차 수정(`1add346`) → 새 세션 재검수 REV-042 **PASS**(blocker 0·should-fix 0·nit 1 [RN-1]), push CI `52838112353`·`52909731108`·`52911527932` 및 PR CI `52909843989`·`52911533615` success(Linux, JUnit 3533건 failures 0·errors 0, POSIX 링크 테스트 skip 없이 통과), `README.md` `compare` 사용법 반영, 오너 확인을 거쳐 PR #116으로 `main`에 병합했다(DONE). Q01b(`FU-017`, BL-020·BL-005)는 LLM 재개 직전으로 보류(DEC-050 D2, DEC-052). be-myagent 배포 중지·API 키 폐기 상태 유지(외부 호출 0) | 버전: 0.4 | 담당/승인: 프로젝트 오너

## 프로젝트 목적 / 대상 / 제약 / 비목표
- **목적**: CI 테스트 증적을 보존하고 결정적으로 판정한다. 실패 원인 후보는 근거가 검증된 LLM 분석으로 제시하는 Evidence-driven QA Agent(`qa-failure-triage`)다. 1인 개발 공개 프로젝트다.
- **대상**: AI 코딩 에이전트와 CI를 쓰는 1인~소규모 팀 개발자. 최초 SUT는 Academy LearningOps v2.1.0(`MyungjuKim0524/AcademyMessageManager`, 읽기 전용)이다.
- **제약**
  - Windows, D 드라이브 우선
  - LLM은 be-myagent만 사용(12/31까지 무료)
  - SUT 수정 금지, 결함 주입은 lab fork에서만
  - 외부 전송은 정제된 Evidence Pack만
- **비목표**: 자동 수정·병합·배포, gstack·LangChain 도입, 평가 A, 마켓플레이스 공개

## 현재 단계 및 승인된 문서
| 문서 | 경로 | 버전·상태 |
|---|---|---|
| 아이디어 | `docs/planning/IDEA.md` | v0.1 APPROVED |
| 기획서 | `docs/planning/PROPOSAL.md` | v0.1 APPROVED |
| 화면 | `docs/planning/UI_SPEC.md` | v0.1 APPROVED |
| 요구사항 | `docs/planning/PRD.md` | v0.1 APPROVED |
| **평가 계획** | `docs/planning/EVALUATION_PLAN.md` | **v1.0 동결**(2026-12-27, FRZ-001) |
| 기술 설계 | `docs/engineering/ARCHITECTURE.md` | v0.1 APPROVED |
| 기반 | `docs/engineering/FOUNDATION.md` | A 확인 / B 실행(T-002) / B-2 병렬 작업 공간 절차 추가 |
| 작업 | `docs/engineering/TASKS.md` | v0.5(병렬 실행 묶음, DEC-048 범위 축소 · DEC-050~052 후속 완료 반영) |
| 결정 | `docs/records/DECISIONS.md` | DEC-001~052 (DEC-020 SafeXml 상한, DEC-021 입력 가드레일 해석, DEC-022 릴리즈 검수 지연 대응, DEC-023 T-202 준비·lab 저장소, DEC-024 T-104 판정 해석·카탈로그 중복, DEC-025 모델 후보 결원 규칙, DEC-026 출력 가드레일 해석, DEC-027 attempt 이력 판정·분류 해석, DEC-028 FU-005 병합과 S-1 처리 순서, DEC-029 T-107 PackBuilder 해석, DEC-030 FU-006 검수 처리·외부 전송 조건, DEC-031 마스킹 합성 규칙, DEC-032 SECRET_KV bare 값 정지 규칙, DEC-033 FU-010·T-111 병렬과 전송 조건, DEC-034 리포트 근거 링크 대상(AC-027), DEC-035 비신뢰 문자열 표시 규칙, DEC-036 토큰 앞 경계, DEC-037 GT-REAL 실제 LLM 실행 시점, DEC-038 T-112 선택지 A~G(pack base·빈 변경 수·러너 경로·리포트 값 표시·BL-014·`log:` 줄 기준·GT-REAL 실호출 방지), DEC-039 T-112 구현 해석, DEC-040~049, DEC-050 Q01 증적 무결성 착수 및 D1·D2 결정, DEC-051 Q02 Comparator 재개 및 D0·D3~D7 결정, DEC-052 BL-034 PEM 개인키 마스킹 FU-018 결정) |
| 배포 | `docs/engineering/DEPLOYMENT.md` | 종료(2026-12-28, §11-1): v0.2(Opus) 배포 중지·API 키 폐기. Sonnet 계열 v0.1·v0.3은 검수 반려 |
| 결과 문서 | `docs/records/RESULTS.md` | 확정(T-403, REV-039 PASS) |
| 검증 기록 | `docs/records/VERIFICATION.md` | v0.1 REV-001~003(줄기 첫 Task 독립 검수), REV-004(T-102 재검증), REV-005·006(줄기 B), REV-007·008(줄기 C), REV-009(T-104), REV-010(독립 설계 검토), REV-011(T-110), REV-012(T-105), REV-013(FU-005), REV-014(T-107), REV-015(FU-006 1차 검수), REV-016(FU-006 재검수), REV-017(FU-009 1차 검수), REV-018(FU-009 재검수), REV-019·REV-020(T-111), REV-021(FU-010), REV-022·REV-023·REV-025(T-109b), REV-024·REV-026(T-112), 병렬 실행 지표; 이후 REV-027~REV-039(최종 독립 검수 PASS), REV-040(FU-016 L3 PASS), REV-041·REV-042(T-303 재검수 PASS), REV-050·REV-051(FU-018 L3 PASS), MEAS-001~007, SIM-001, FRZ-001, SCAN-001. 전체 목록은 VERIFICATION 맨 앞 색인 |

## 기준 커밋 / 브랜치 / 실행 환경
- 저장소: https://github.com/MyungjuKim0524/qa-failure-triage (공개, `main`). 기준 커밋은 첫 커밋(설계 문서)이다.
- 커밋 작성자 메일은 저장소 로컬 설정으로 GitHub noreply를 쓴다(공개 기록에 개인 메일 노출 방지).
- 실행 환경은 FOUNDATION A 참조.

## 운영 프로필 / 원본 문서 경로 매핑
- **Standard** 프로필(공개 저장소라서 외부 독자가 요구, 설계, 결정, 검증 기록을 따라가며 결과를 재현·검증할 수 있어야 한다)
- 추가 문서: `docs/planning/EVALUATION_PLAN.md` = PRD 성공 지표의 상세 원본. 측정 결과는 VERIFICATION에 기록한다.
- 선택 템플릿 `templates/optional/API_SPEC.md`, `DB_SCHEMA.md`는 복사하지 않았다. API·DB 요약은 ARCHITECTURE에 두고, API 계약은 P3에서 `docs/api/openapi.json`으로 생성한다.

## 실행 모드 / 추천 등급 / 실제 모델
- 현재: **FU-016(PR #114) · BL-018(PR #115) · FU-018(PR #117) · T-303(Q02 Comparator, REV-042 PASS·PR #116) 모두 `main` 병합 완료(DONE)**. 작업할 때 기준: 추천 M2, L3 Task(T-106, T-109a, T-110, T-112, T-209, FU-016, FU-017, FU-018)와 줄기 B·E, T-108a는 M3(Opus), 독립 검수 세션도 M3 새 세션.
- Main 세션 모델: Claude Opus 5.5로 설계 → Sonnet 5.5로 전환(2026-12-21, 사용자 지정). 줄기별 모델은 TASKS §병렬 실행 묶음.

## 현재 Task / 상태 / 승인 범위
- 설계 문서 일괄 승인(2026-12-21): 추천안 전체, slug `qa-failure-triage`
- T-001 완료(2026-12-21): git init, `.gitignore`, README 골격, 공개 원격 생성, 커밋 대상 개인정보 검사 통과
- T-002 DONE(2026-12-21, 커밋 3cc9d0a): venv·의존성 고정·골격·ruff/pytest/CLI 통과. 증거는 FOUNDATION B·C
- T-003 DONE(2026-12-21): Actions run 50744444569 success(26초), JUnit artifact `junit` 존재(보존 만료 2027-01-20). 사용자 확인 완료
- `t-002-foundation`을 main에 병합(승인됨, main 05745b5)
- **병렬 실행 방식 승인(2026-12-21)**: 투입 시간을 늘리는 대신 병렬화(DEC-014). 목표일 MVP 12/29, LLM 평가 12/26, 한계일 1/2·12/31(측정 전 가정이며 보장 아님).
- **범위 동결(사용자 확인 2026-12-21)**: MVP(12/29, AC-001~044·048~050)까지 범위를 늘리지 않는다. 새 아이디어는 `docs/engineering/TASKS.md` 백로그에만 기록한다.
- G0 완료: T-101(PR #2)과 T-108a(PR #3) 병합. 시작 프롬프트는 `docs/engineering/STREAM_PROMPTS.md`.
- **줄기 첫 Task 병합(2026-12-21)**: T-103(PR #14), T-201(PR #15), T-106(PR #16, L3 독립 검수 3회 후 PASS). `main` 60a8865에서 ruff 통과, pytest 363 passed, push CI 성공. 기록은 VERIFICATION REV-001~003. 후속 수정 FU-001~004는 TASKS §병합 후 후속 수정.
- **T-102 병합(2026-12-21 KST)**: PR #18(`ec86c27`), pytest 442 passed, push CI 성공. fixture 줄바꿈 고정(PR #19 `.gitattributes`). 재검증 기록은 VERIFICATION REV-004.
- **줄기 B FU-001·T-109a 병합(2026-12-22)**: PR #21(`779300e`), PR #22(`aed34e9`). L3 독립 검수 REV-006 PASS, REV-005 REVISE → PASS. `main` `aed34e9`에서 ruff 통과, pytest 564 passed, push CI 성공. FU-001 잔여 형태는 백로그 BL-004.
- **줄기 C FU-002·003·T-207a 병합(2026-12-22)**: PR #24(`5ca1bf4`), PR #25(`7987db6`). 검수 REV-007 PASS, REV-008 REVISE → REVISE → PASS. `main` `7987db6`에서 ruff 통과, pytest 645 passed, push CI 성공. T-207a가 EVALUATION_PLAN을 v0.4로 바꿨다(근거 유효율 분모는 오너 결정). 1차 검수 세션이 사용자 지시로 수정 커밋을 작성했고, 판정은 별도 재검수 세션이 내렸다.
- **T-104·T-110·T-202 착수(2026-12-22)**: Orca 워커로 실행한다(`D:\QA_agent`가 Orca 폴더 프로젝트라 워커별 worktree를 만들 수 없어, 기존 `D:\QA_agent_wt\stream-*`에서 작업). T-202는 사용자가 "준비만" 승인 후 Q-1~3 결정과 lab 저장소 생성을 승인했다(DEC-023). 독립 설계 9건은 사용자가 `D:\indep-design`(요청서 + SUT `9170637`)에서 다른 계열 에이전트 세션으로 실행한다.
- **T-202·T-104 병합(2026-12-23)**: PR #29(`c3d666a`, 카탈로그 27건, 독립 9건 실현 가능성 RETURN 0), PR #30(`a4590c8`, 검수 REVISE → PASS). `main` `a4590c8`에서 ruff 통과, pytest 745 passed, push CI 성공. 판정 해석과 카탈로그 중복 처리는 DEC-024. lab `main`은 Dependabot 설정 삭제 커밋 `7b9beaa`가 더해졌다.
- **릴리즈 검수 지연(2026-12-22)**: v0.1이 28시간 넘게 검수 중이다. Opus 후보 릴리즈를 미리 신청했고, 날짜별 기준(12/24 튜닝 0회, 12/29 LLM 평가 BLOCKED로 MVP 마감, 12/30 무료 기간 내 마지막 승인일)을 정했다(DEC-022). 릴리즈와 무관한 줄기 A·B·C·D와 T-202~206은 그대로 진행한다.
- **T-108 스파이크 완료(2026-12-22)**: v0.2(Opus 계열, 검수 3분)로 측정했다. 응답 텍스트는 항상 코드 펜스로 감싸져 오고, 플랫폼 자체 검사 결과 `guardrail`이 붙는다. 인젝션 pack만 본문 없는 403이 났다(2026-12-26 새 세션에서도 재현, 문구를 뺀 변형은 200, MEAS-002). 병합된 T-109a 코드가 실제 응답 7/7을 수용했다. 기록은 DEPLOYMENT 10-1, VERIFICATION MEAS-001. 스크립트가 요청 본문에 로컬 메타데이터를 실어 보낸 문제는 INC-001(영향 낮음, 재발 방지 완료). T-109b 추가 지시는 TASKS.
- **T-203·T-110 병합(2026-12-23)**: PR #34(`bf962e5`, 주입 배치 1 8건 모두 의도한 분류가 증적에 드러남, lab PR은 병합 없이 닫음), PR #35(`5d27053`, L3 독립 검수 REVISE → PASS, REV-011). `main` `5d27053`에서 ruff 통과, pytest 1236 passed, push CI 성공. 출력 가드레일 해석은 DEC-026. 범위 밖 발견은 FU-005(입력 가드레일, L3)·BL-005. T-107·T-111·T-112·T-301 인계는 TASKS 각 행.
- **T-105 병합(2026-12-23)**: PR #37(`b139a99`). 검수 REVISE → PASS(REV-012). 50027729111이 UNSTABLE로 판정된다. 원인 미확인 재시도 성공도 UNSTABLE(DEC-027), lint 등 코드 품질 step은 ENVIRONMENT에서 제외(PRD AC-014 주석, 오너 승인). `main` `b139a99`에서 ruff 통과, pytest 1397 passed.
- **T-204·T-205·FU-005 병합(2026-12-23)**: PR #39(`8334bce`)·#40(`9255c6e`) 주입 배치 2·3(MATCH 14+3, P04 PARTIAL, P03 MISMATCH, lab PR은 병합 없이 닫음), PR #41(`37c2285`, L3 독립 검수 ASK → 오너 결정으로 병합, REV-013·DEC-028). `main` `37c2285`에서 ruff 통과, pytest 1554 passed, push CI 성공. 입력 가드레일 S-1(기존 결함, 비밀값 누출)은 FU-006으로 고치며, 그 전에는 실제 데이터 pack을 외부로 보내지 않는다. P03 재설계·P04 갱신·F02·F03 증적 run은 FU-007. 줄기 A T-107 시작(test_key 형식은 오너 결정 후 구현).
- **FU-007·T-107 병합(2026-12-25)**: PR #43(`514e9ad`, P03 v2 MATCH, P04 예상 갱신, F02·F03 증적 run, 카탈로그 v0.4), PR #44(`896ac6f`, PackBuilder, 검수 REVISE → REVISE → PASS, REV-014·DEC-029). `main` `896ac6f`에서 ruff 통과, pytest 1693 passed, push CI 성공. 실제 실패 run pack은 로컬에서만 만들었다(DEC-028). FU-006은 L3 검수 REVISE(블로커 0, REV-015)로 SF-1 수정과 오너 결정 Q-1·Q-2를 기다린다. 후속은 FU-008, 한계 기록은 BL-008·BL-009.
- **FU-006 오너 결정(2026-12-25, DEC-030)**: SF-1을 같은 브랜치에서 고치고(수정 범위는 TASKS FU-006 행) 새 세션 L3 재검수를 한다. 출력 재검사는 1패스를 유지한다. SECRET_KV bare 값 삼킴(BL-009)은 FU-009(L3, FU-006 병합 뒤)로 열었다. 실제 데이터 pack 외부 전송은 FU-006·FU-009 병합 뒤로 미룬다. be-myagent 배포가 중지된 상태임을 오너가 확인했다. 검수 worktree `review-a-104`·`review-b-fu005`는 정리한다(판정 요약은 REV-014·REV-015, 전체 검수 보고는 저장소 밖 보존).
- **FU-006 병합(2026-12-25)**: PR #47(`83fd320`). REVISE 1회차(SF-1)를 새 세션 L3 재검수가 PASS(REV-016, nit 4)로 판정했다. `main` `83fd320`에서 ruff 통과, pytest 1901 passed, push CI 성공. 마스킹 합성 규칙은 DEC-031과 ARCHITECTURE에 있다. S-1은 해소됐다. 실제 데이터 pack 외부 전송은 FU-009 병합 뒤에 한다(DEC-030 4번, 2026-12-26 FU-009 병합으로 충족). 이름 64자 상한 한계는 BL-010, nit N-2·N-3은 FU-009에 넘겼다.
- **T-112 병합(2026-12-26)**: PR #69(`ef1b64b`). `qa-agent analyze`(run 폴더 → 판정 → 분류 → pack → LLM 선택 → 리포트, 기본 오프라인), `git:` 근거 commit 고정 URL(DEC-034), GT-REAL·RERUN·PROBE·BASE 오프라인 끝까지 실행. 검수 REV-024 REVISE → REV-026 PASS. `main`에서 pytest 3024 passed, MANIFEST 145 OK, push CI 성공. 구현 해석 DEC-039. P1 끝(T-112). 오너 실제 전송은 MEAS-002(합성 run 1건 200 ACCEPTED, 판정 불변). 남은 일: AC-027 수동 확인, FU-011(진행 중).
- **T-109b 병합(2026-12-26)**: PR #67(`2777a50`). 녹화·재생 Provider(전송 payload SHA-256 키), 플랫폼 guardrail 차단은 PROVIDER_INVALID·재시도 없음, `session_id` 미전송, 실제 호출 CLI `qa-agent llm call`(결과 `qa-agent-llm-call/1`, 누출 검사 exit 3, 로그 보존). 검수 REV-022 REVISE → REV-023 REVISE → REV-025 PASS(수정 2회). `main`에서 pytest 2817 passed, push CI 성공. 실제 호출 3회는 MEAS-002(AC-025 PASS, 인젝션 pack만 본문 없는 403 → SEC-003 릴리즈 경로 "막힘", BL-031). 남은 거짓 양성은 BL-027·BL-028(실패 닫힘).
- **FU-010 병합(2026-12-26)**: PR #59(`9d48913`). GitHub·API·JWT 토큰 탐지기가 `-`·`_` 바로 뒤 토큰을 보지 못하던 결함(BL-011)을 고쳤다. 앞 경계는 ASCII 영숫자만 막고, JWT는 옛 패턴에 새 시작을 extra로 더했다. 퍼징 비밀 누출 365→99 등 감소, 늘어난 출력 1패스 거부는 실패 닫힘으로 수용(Main 판정 A, DEC-036 5번, REV-021 확인). `main`에서 pytest 2671 passed, push CI 성공. 후속 BL-015~019
- **T-111 병합(2026-12-26)**: PR #56(`fa4f98e`). Markdown 리포트 생성기(AC-026 섹션 순서, "후보" 표기, pack ref 앵커 링크). 독립 검수 REV-019 REVISE → 수정 → REV-020 PASS. 비신뢰 문자열 표시 규칙 DEC-035. `main`에서 pytest 2252 passed, push CI 성공. 남은 nit은 BL-013, `rules`→`parsers` 의존은 BL-014·T-112 인계
- **FU-009 병합(2026-12-26)**: PR #51(`94dd1a5`). SECRET_KV bare 값이 다음 비밀 키를 삼키던 결함을 고쳤다. 기존 패턴은 그대로 두고 정지 패턴을 더하는 설계는 검수가 Main 해석으로 수용했다. L3 검수 REVISE(REV-017) → 수정 1회차 → 재검수 PASS(REV-018, nit 5). `main` `94dd1a5`에서 ruff 통과, pytest 2003 passed, push CI 성공. 규칙과 한계는 DEC-032이고, 1패스 상위집합까지 보장한다. 적대 입력에서 값 단위 비단조 사례가 있으며 모두 수정 전과 같은 결과다. FU-006·FU-009 병합으로 실제 데이터 pack 외부 전송 선행 조건(DEC-030 4번)을 충족했다. 남은 형태는 BL-011·BL-012다.
- **FU-016(Q01a) DONE(2026-12-31, DEC-050, PR #114)**: 브랜치 `s-a/fu-016-rawstore-read-verify`(기준 `main` `06c970d`). 변경 전 코드에서 N2b(JUnit `<failure>` + `collection.json` 동시 변조) `FAIL → PASS` 실증. `RawStore.read_bytes` 상시 MANIFEST·SHA-256 검증(단일 읽기 TOCTOU 제거), `_path`·`verify_manifest` 중간/끝 링크(junction·symlink) 거부, `analyze` 무결성 오류(`AnalyzeError("evidence integrity failed: <rel>")`, exit 1, `report.md` 미생성) 및 `summary.json` `input_digest` 추가. N1~N8·Windows NTFS junction 실측(3/3 PASS)·`ruff`·`pytest`(전체 3,427건 중 수정 후 `test_store_repository.py` 64/64 PASS 포함)·보관본 20 run 골든 회귀(차이 0, `17.018s → 35.204s`)·`verify-archive` 145 OK·diff 비밀 스캔 0건 확인. **L3 독립 검수 REV-040 PASS(2026-12-31)**: 검수 worktree에서 골든 20/20 동일(`input_digest`만 추가, `report.md` 바이트 동일)·우회 탐침 14/14·pytest 3431 passed·`verify-archive` 145 OK를 다시 확인했다. nit 3(`_peek_repo`·eval 적격 검사의 `collection.json` 직접 읽기, 시간 약 2배, 링크 rel의 `exists` 예외)은 차단 아님. push CI run 52824454898 success(Linux, JUnit 3457건, 링크 테스트 4건 skip 없이 통과) 및 오너 확인 후 PR #114로 `main` 병합. Q01b(`FU-017`)는 LLM 재개 직전 보류. 설계 초안 폴더 `qa-q01-q02-design-20261231/`는 로컬 참고용(미커밋).
- **T-303(Q02 Comparator) DONE(2026-12-31, DEC-051, PR #116)**: 브랜치 `s-a/t-303-comparator`(`origin/main` `665800d` 위로 rebase). D0·D3~D7 오너 확정 후 `domain/comparison.py`(frozen 모델)·`rules/judge.py`(`used_check_cases` 읽기 전용 추가, 기존 본문·시그니처 0줄 변경)·`rules/compare.py`(순수 비교기 `compare-1`, run 비교 가능성 `base == PASS` 엄격, 비필수 `base_check_unusable`→`INCOMPARABLE_PARTIAL`, 우선순위 `INCOMPARABLE > REGRESSION > INCOMPARABLE_PARTIAL > CHANGED > SAME`, `gate_verdict` 합성)·`report/markdown.py`(상단 비교 블록 AC-017·`render_comparison`, 무비교 시 바이트 동일)·`report/cli.py`(`qa-agent compare`, `analyze --compare-base`) 구현. 자체 검증 결과는 TASKS `T-303` 행 참조. **독립 검수 REV-041(2026-12-31) REVISE** → 1회차 수정(`1add346`) → **새 세션 재검수 REV-042(2026-12-31) PASS**(blocker 0·should-fix 0·nit 1 [RN-1]): SF-1/AC-024 탐침 5/5 DETECTED, 변이 16/17 KILLED(`R1`~`R15`·`S1a`), 골든 20/20 바이트 동일(0/40), pytest 3502 passed·31 skipped(총 3533, 실패 0), `ruff`·`verify-archive` 145 OK·비밀 스캔 0건. push CI `52838112353`·`52909731108` 및 PR CI `52909843989` success(Linux, JUnit 3533건 failures 0·errors 0, POSIX 링크 테스트 skip 없이 통과), `README.md` `compare` 사용법 반영 및 오너 확인 후 PR #116으로 `main` 병합(VERIFICATION REV-042).
- 다음 행동(12/21 기록): 줄기 A는 T-102, 줄기 B는 FU-001 처리 후 T-109a(전송은 `guarded_send`로만), 줄기 C는 FU-002·FU-003 처리 후 T-207a. T-108 7~12단계(릴리즈 v0.1, 키, 배포, 스파이크, 배포 중지)는 다음 작업일 하루에 몰아서 진행한다. Docker Desktop은 12/24 전에 켠다.

## 완료 작업 요약 및 증거
- 2026-12-21 SUT, CI, VibeCoding 표준, gstack, be-myagent 문서, AI-Secretary-Pro를 분석했다. 결론은 DECISIONS에 있다.
- 2026-12-21 **CI 증적 백업**: `evidence-archive/`(run 20건, 파일 145개, 24MB, `MANIFEST.sha256` 검증 OK, 비밀 패턴 0건). 색인과 초기 가설(미검증)은 `evidence-archive/README.md`에 있다.
  - 확인 사실 1: run 50027729111은 같은 SHA에서 attempt 1 실패, attempt 2 통과했다(flaky 실증).
  - 확인 사실 2: run 50702947696의 테스트 수가 SUT README와 일치한다(unit 227+1 skip, postgres 141, vitest 123, e2e 5).

## 미해결 문제·차단 사항·사용자 결정 대기
| # | 항목 | 필요한 것 |
|---|---|---|
| 1 | 2027-01-01 이후 be-myagent 요금 | **영향 없음(2026-12-28)**: 배포 중지·API 키 폐기(DEPLOYMENT 11-1). 다시 호출하려면 요금 확인 후 재배포한다 |
| 2 | be-myagent 플로우에 쓸 모델(Opus vs Sonnet) | **결정됨**: Sonnet 계열 릴리즈 검수 반려로 비교 측정을 못 했고 Opus v0.2 단일 후보로 실행했다(DEC-025, MEAS-003). AC-050 BLOCKED(외부). 처음 계획은 측정으로 결정(DEC-019) |
| 3 | 실제 실패 5건의 정답 라벨 | **완료(2026-12-26)**: GT-REAL 6건(실패 5 + 같은 SHA 재시도 1) 라벨 동결(REV-031, labels `fae51443…`) |
| 4 | Docker 데몬 미기동 | **해소(2026-12-26)**: 오너가 Docker Desktop 기동. PG는 named volume `qa-agent-pg`(D 드라이브, DEC-040) |
| 5 | be-myagent 릴리즈 검수: v0.2(Opus) 완료(3분), Sonnet 계열 v0.1·v0.3 미통과(오너 확인 2026-12-27) | **결정됨**: Sonnet 계열 반려(구조화 출력 카드 오류, DEPLOYMENT), T-208은 Opus v0.2 단일 후보로 실행(MEAS-003), AC-050은 BLOCKED(외부)(DEC-025) |
| 6 | 실제 데이터 pack 외부 전송 단계 시작(T-109b 실제 pack, T-112, 평가 배치) | **완료(2026-12-28)**: 실제 호출은 MEAS-002~004·MEAS-006으로 끝났다. 당시 기록: FU-006(PR #47)·FU-009(PR #51)·FU-010(PR #59) 병합으로 조건 충족(DEC-033 2번). **오너 사전 승인(2026-12-26, DEC-033 갱신)**: FU-010 병합 뒤 T-109b·T-112를 시작하고, 평가 배치는 의존 충족 때 시작한다. be-myagent 배포·API 키 설정은 실제 호출 직전에 오너에게 요청하고 끝나면 중지한다(DEC-013) |

**2026-12-21 확정 사항**
- **커밋·push·병합 권한(승인됨)**: 줄기 세션은 자기 브랜치(`s-<줄기>/…`)에만 커밋·push한다(개인정보·비밀 스캔 통과 후). `main` 병합은 Main이 CI 통과를 확인하고 수행하며 사용자에게는 일 단위로 보고한다. 줄기 세션은 `main`에 직접 push·병합하지 않는다. force push, 태그, 원격 저장소 설정 변경은 사용자 승인 대상이다.
- **문서 문구 규칙(승인됨)**: 커밋하는 문서는 작성 목적이나 소속을 드러내는 표현 대신 기술적 근거로 서술한다. 금지 단어 목록은 저장소 문서에 적지 않고 커밋 전 스캔 절차(작업 기록의 스캔 명령)로만 관리한다.
- 투입: 하루 약 12시간(20시간 증량안은 기각, DEC-014). 병렬 실행으로 임계 경로를 줄인다. 목표 MVP 12/29, LLM 평가 12/26.
- be-myagent 운영자 제공 모델: Claude 계열(Opus, Sonnet 등).
- 라벨 검토: Codex·Antigravity 같은 다른 계열 에이전트로 블라인드 교차 검토(EVALUATION_PLAN §6).
- **T-405(CI 연동) 추가 승인(2026-12-21, DEC-015)**: MVP 이후 선택 작업. lab fork에서 LLM 없이 실행하며 MVP 100% 정의에는 포함하지 않는다. 시작 전 별도 승인.
- **검토 보완 3건 반영 승인(2026-12-21)**: 평가 주입 결함의 1/3을 다른 계열 에이전트가 독립 설계(DEC-016, T-202), 자체 CI 품질 게이트(DEC-017, 선택 T-404a, `pip-audit` 도입은 시작 전 승인), 녹화 응답 재생(DEC-018, T-109b·T-402). MVP 정의에 AC-048·049 추가.
- **모델 선택 절차 승인(2026-12-21, DEC-019)**: Sonnet 계열 우선 추천을 철회하고 측정 기반으로 변경(근거였던 지연 차이가 크지 않고 분류 정확도는 측정한 적이 없음). dev split 후보 2개 비교, 선택 규칙 사전 등록, test split은 선택에 쓰지 않음.
- 동료 인터뷰: 하지 않는다. 본인 사용 기록(dogfooding)과 교차 에이전트 검토로 대체한다.

## 다음 Task / 읽을 문서 / 다음 행동
- **FU-018(BL-034 PEM 개인키 마스킹, DEC-052, L3) DONE**: 브랜치 `s-b/fu-018-pem-mask`(`fcf86c1`)에 대한 새 세션 L3 독립 검수 **REV-050 REVISE**(blocker 0·should-fix 1: `pem_spans` $O(L \times B)$ 이차 시간·nit 3) → 사용자 지시로 검수 세션이 1회차 수정 `c78f79b` 작성($O(L + B)$ 투포인터, 적대 블록·PackBuilder 앞/가운데 창 테스트 보강). **새 세션 L3 좁힌 재검수 REV-051 PASS**(blocker 0·should-fix 0·nit 1, 투포인터 동치·선형성 확인). push CI run 52909884882 success(`caa1539`, Linux, JUnit 3498건 failures 0·errors 0·skipped 70[`evidence-archive/` 부재 46·PG 24], 격리 테스트 5건·POSIX symlink 2건 skip 없이 통과). 오너 확인 후 PR #117로 `main` 병합(**DONE**, 2026-12-31). 범위·근거·측정은 DEC-052와 TASKS FU-018 행·VERIFICATION REV-050·051. FU-017(BL-020·BL-005)은 계속 보류
- **BL-018·BL-041(PR #115, 2026-12-31)**: CI `timeout-minutes: 15`와 REV-040 N-1 백로그 등록을 병합했다. GitHub Actions 성능 저하로 PR CI가 대기열에 있는 동안, 대기 스크립트 결함으로 CI 결과 전에 병합됐다. 병합 후 `main` push CI(run 52831348728)로 확인한다
- **INJ-N03 실데이터 비교(MEAS-007, 2026-12-31)**: T-303 C14 폴백 항목을 lab 새 run 2개(`main` 빈 커밋 `8f9000f` push run `52918491435` → PR #5 재오픈 run `52918548498`, PR #5는 병합 없이 다시 닫음)로 확인했다. Judge `PASS`, `compare` REGRESSION·gate BLOCKED(`pytest-postgres` 141→128, DISAPPEARED 13). LLM 호출 0, 동결 평가 수치 불변
- **현재 대기**: `FU-016`(PR #114)·`BL-018`(PR #115)·`FU-018`(PR #117)·`T-303`(PR #116) 모두 `main` 병합 **완료(DONE)**. 다음 후보는 오너 승인 시 진행(MVP 이후 백로그·선택 Task 중 선택). `FU-017`(Q01b, BL-020·BL-005)는 외부 LLM 호출 재개 직전까지 보류(DEC-050, DEC-052).
- 읽을 문서: AGENTS.md, 이 문서, TASKS.md 후속·백로그, DECISIONS.md `DEC-050`~`DEC-052`, VERIFICATION.md `REV-040`·`REV-042`·`REV-051`

## 마지막 갱신 시점
- 2026-12-25(FU-007·T-107 병합, REV-014·REV-015, DEC-029, ARCHITECTURE Evidence Pack 규칙, FU-008, BL-008·BL-009; FU-006 오너 결정 DEC-030, FU-009; FU-006 병합 REV-016·DEC-031, BL-010; FU-009 시작; 2026-12-26 FU-009 검수 REV-017, BL-011·BL-012; FU-009 병합 REV-018·DEC-032; DEC-033 FU-010·T-111 시작; T-111 검수 REV-019 REVISE; DEC-034 AC-027 링크 대상, PRD AC-027 갱신; T-111 병합 REV-020·DEC-035, BL-013·BL-014; 다음 단계 사전 승인(DEC-033 갱신); FU-010 병합 REV-021·DEC-036, BL-015~019; T-109b·T-112 시작; DEC-037 GT-REAL 실행 시점; T-109b 검수 REV-022 REVISE, BL-020·BL-021; T-109b 재검수 REV-023 REVISE, BL-022·BL-023; T-112 검수 REV-024 REVISE, BL-024~026; DEC-038 T-112 선택지 A~G, EVALUATION_PLAN v0.7, BL-014 닫음, FU-011; T-109b 병합 REV-025, DEPLOYMENT 10-2, BL-027~030; T-112 병합 REV-026, DEC-039, DEPLOYMENT 10-3; FU-011 시작; 오너 실제 호출 MEAS-002, DEPLOYMENT 10-4, BL-031; FU-011 검수 REV-027 REVISE, T-207b 인계, BL-032; DEC-040 일정 만회, T-301·T-206 준비 범위; T-301 검수 REV-028 REVISE, T-302 적재 방식 인계; FU-011 병합 REV-029, BL-033, T-207b 작업 범위; DEC-041 미전송 케이스 처리, EVALUATION_PLAN v0.8; T-301 재검수 REV-030 REVISE, 2회차 범위; DEC-042 T-206 라벨 확정 규칙, EVALUATION_PLAN v0.9; T-206 라벨 병합 PR #80, GT-REAL 오너 2차 수정 반영; T-206 교차 검토·동결 REV-031; T-301 병합 REV-032, ARCHITECTURE·FOUNDATION DB 절; T-207b 검수 REV-033 REVISE, DEC-043, EVALUATION_PLAN v0.10, FU-012, BL-034, T-302 작업 범위; FU-012 검수 REV-034 REVISE, DEC-044, FU-013, BL-035; T-302 검수 REV-035, DEC-045 사용량 절약 운영, FU-014; FU-012 병합 PR #86, REV-034 1회차 재확인, ARCHITECTURE report step 로그 규칙; T-207b 병합 PR #88, REV-036, BL-036, ARCHITECTURE eval 줄; 2026-12-27 FU-013 검수 REV-037 REVISE, BL-037, FU-014 주의; FU-013 병합 PR #91, REV-037 1회차 재확인, ARCHITECTURE report step 로그 앞+뒤 규칙; EVALUATION_PLAN v1.0 동결 FRZ-001, T-208 선행 조건 충족; T-208 Opus 단일 후보 DEC-025 적용; T-208 dev 실행 MEAS-003, DEPLOYMENT 10-5·Sonnet 반려 사유; DEC-046 배포 유지 기간, MEAS-003 모니터링 대조; T-209 실행 범위; T-302 병합 PR #98, REV-038, ARCHITECTURE 데이터 모델·store, FOUNDATION rebuild 재현; T-209 test 실행 MEAS-004, DEPLOYMENT 10-6; DEC-047 분류 규칙 v1.1 후보, FU-015; DEC-048 범위 축소, PRD AC 범위 표시; SIM-001 v1.1 시뮬레이션; 2026-12-28 MEAS-005 B0 수동 분석, BL-038; T-402 README 재작성, T-403 RESULTS 초안, DEC-003 gstack 커밋 고정, MEAS-004 OWNER F1 정정; T-404 SCAN-001, DEC-049 pip-audit; REV-039 최종 검수 REVISE·1회차 문구 수정·재검수 PASS, AC-043 PASS; MEAS-006 데모 녹화, examples/demo; DEC-046 종료: 배포 중지·키 폐기; README 시연 영상; REV-031 해소 순서·OWNER 설계 표기 정정; '틀린 5건' 문구 정정(README·RESULTS·MEAS-004); 2026-12-30 마감 상태 정합성(CURRENT_STATE 상태·문서 표·미해결·다음 Task, TASKS T-402·MVP 정의·P3·P4, DEPLOYMENT 상태); 2026-12-31 Q01a(`FU-016`, DEC-050) REV-040 PASS·PR #114 병합 DONE, Q01b(`FU-017`) 보류 기록; BL-018 닫음·BL-041 등록 PR #115; DEC-052 BL-034 `FU-018` REV-050→REV-051 PASS·PR #117 병합 DONE; Q02 Comparator(`T-303`, DEC-051) REV-041 REVISE·1회차 수정 `1add346`; REV-042 재검수 PASS · push/PR CI 성공 · README 반영 · `origin/main` rebase · PR #116 병합 DONE; INJ-N03 실데이터 비교 MEAS-007; README 최신화(무결성 검증·비교기 구조·한계 BL-039·BL-040)·BL-034·BL-035 DONE 표시)

## 기반 및 서비스 생명주기 상태
- FOUNDATION A 확인, B 실행(2026-12-21)
- be-myagent: 검수 완료 릴리즈 v0.2(Opus 계열). 스파이크 동안만 배포(2026-12-22 22:32~23:22) 후 중지. API 키 `qa-failure-triage`(대상 Agent 1개, 30일). Playground 합성 pack 5건 시험은 Opus·Sonnet 모두 5/5(`docs/records/T-108-pack-results.txt`). 2026-12-25 배포 중지 상태를 오너가 확인했다. 2026-12-26 14:17~14:27 실제 호출 4건을 위해 배포했고 끝난 뒤 중지했다(MEAS-002). 2026-12-27 19:24~20:13 T-208 dev 27건을 위해 배포했고 끝난 뒤 중지했다(MEAS-003). 2026-12-27 21:30 T-209를 위해 재배포했고 DEC-046대로 켜 두었다(165건, MEAS-004). 2026-12-28 데모 1건(MEAS-006) 뒤 배포 중지·API 키 폐기(DEPLOYMENT 11-1). 실제 호출 종료

## 보안 관련 차단 및 인계
- 적용 절: S2, S3, S6, S7, S8
- 유출 의심 없음
- 입력 가드레일 S-1(이름 그룹이 같은 줄의 비밀 키를 삼켜 값이 남는 기존 결함, 실제 데이터 0건): FU-006 병합 전에는 실제 데이터로 만든 pack을 외부로 보내지 않는다(DEC-028). FU-006(PR #47, S-1 해소)과 FU-009(PR #51, SECRET_KV bare 값 삼킴)가 병합되어 실제 데이터 pack 외부 전송 조건(DEC-030 4번)을 충족했다. 남은 탐지 한계는 DEC-031·DEC-032·DEC-036·DEC-052와 BL-010·BL-012·BL-015~019에 있다. 토큰 앞 경계(BL-011)는 FU-010(PR #59)으로 고쳐 실제 데이터 pack 외부 전송 조건(DEC-033 2번)을 충족했고, PEM 개인키 마스킹(BL-034)은 FU-018(PR #117, REV-051 PASS)로 반영했다.
- 가드레일 Task(T-106, T-109, T-110)는 L3 독립 검수가 필수다.

## 선택 운영 상태
- CI: 구성·성공 확인(T-003, BL-018 PR #115 `timeout-minutes: 15`). lab 저장소: https://github.com/MyungjuKim0524/AcademyMessageManager-lab (공개 복사본, `main` `9170637`, DEC-023).
