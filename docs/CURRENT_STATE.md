# 현재 상태

상태: BUILD 진행(T-002·T-003 작성 완료, 커밋 승인 대기) | 버전: 0.1 | 담당/승인: 프로젝트 오너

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
| **평가 계획** | `docs/planning/EVALUATION_PLAN.md` | v0.1 APPROVED (동결 전) |
| 기술 설계 | `docs/engineering/ARCHITECTURE.md` | v0.1 APPROVED |
| 기반 | `docs/engineering/FOUNDATION.md` | A 확인 / B 실행(T-002) |
| 작업 | `docs/engineering/TASKS.md` | v0.1 계획 |
| 결정 | `docs/records/DECISIONS.md` | DEC-001~013 |
| 배포 | `docs/engineering/DEPLOYMENT.md` | 미작성(T-108에서 be-myagent 릴리즈 절차 작성) |
| 검증 기록 | `docs/records/VERIFICATION.md` | 미작성(첫 기록은 T-108) |

## 기준 커밋 / 브랜치 / 실행 환경
- 저장소: https://github.com/MyungjuKim0524/qa-failure-triage (공개, `main`). 기준 커밋은 첫 커밋(설계 문서)이다.
- 커밋 작성자 메일은 저장소 로컬 설정으로 GitHub noreply를 쓴다(공개 기록에 개인 메일 노출 방지).
- 실행 환경은 FOUNDATION A 참조.

## 운영 프로필 / 원본 문서 경로 매핑
- **Standard** 프로필(포트폴리오 문서 가치 때문)
- 추가 문서: `docs/planning/EVALUATION_PLAN.md` = PRD 성공 지표의 상세 원본. 측정 결과는 VERIFICATION에 기록한다.
- 선택 템플릿 `templates/optional/API_SPEC.md`, `DB_SCHEMA.md`는 복사하지 않았다. API·DB 요약은 ARCHITECTURE에 두고, API 계약은 P3에서 `docs/api/openapi.json`으로 생성한다.

## 실행 모드 / 추천 등급 / 실제 모델
- 현재: PLAN 완료. 다음: BUILD(T-001~). 추천 M2, L3 Task(T-106, T-109, T-110, T-112, T-209)는 M3.
- 설계 세션 모델: Claude Opus 5.5(Claude Code)

## 현재 Task / 상태 / 승인 범위
- 설계 문서 일괄 승인(2026-12-21): 추천안 전체, slug `qa-failure-triage`
- T-001 완료(2026-12-21): git init, `.gitignore`, README 골격, 공개 원격 생성, 커밋 대상 개인정보 검사 통과
- T-002 작업 완료(2026-12-21, 브랜치 `t-002-foundation`, **미커밋**): venv·의존성 고정·골격·ruff/pytest/CLI 통과. 증거는 FOUNDATION B·C
- T-003 작성 완료(미커밋): `.github/workflows/ci.yml`. 완료 조건인 Actions 1회 성공은 push 승인 후 확인
- 다음 행동: 사용자 검토 → 커밋·push 승인 → Actions 결과 확인 → T-003 종결 → T-101

## 완료 작업 요약 및 증거
- 2026-12-21 SUT, CI, VibeCoding 표준, gstack, be-myagent 문서, AI-Secretary-Pro를 분석했다. 결론은 DECISIONS에 있다.
- 2026-12-21 **CI 증적 백업**: `evidence-archive/`(run 20건, 파일 145개, 24MB, `MANIFEST.sha256` 검증 OK, 비밀 패턴 0건). 색인과 초기 가설(미검증)은 `evidence-archive/README.md`에 있다.
  - 확인 사실 1: run 50027729111은 같은 SHA에서 attempt 1 실패, attempt 2 통과했다(flaky 실증).
  - 확인 사실 2: run 50702947696의 테스트 수가 SUT README와 일치한다(unit 227+1 skip, postgres 141, vitest 123, e2e 5).

## 미해결 문제·차단 사항·사용자 결정 대기
| # | 항목 | 필요한 것 |
|---|---|---|
| 1 | 2027-01-01 이후 be-myagent 요금 | 오너 확인(평가는 12/28 완료 목표라 영향 작음) |
| 2 | be-myagent 플로우에 쓸 모델(Opus vs Sonnet) | T-108에서 결정. 추천: **Sonnet을 기본으로 고정**(지연이 짧아 세션 제한 아래에서 처리량이 높음). 평가 v1.0 동결 후에는 바꾸지 않음 |
| 3 | 실제 실패 5건의 정답 라벨 | T-206에서 함께 진행 |
| 4 | Docker 데몬 미기동 | P3 전에 기동 |

**2026-12-21 확정 사항**
- 투입: 하루 약 12시간 → 일정을 당김(TASKS). 목표 완료 1/2, LLM 평가 12/28.
- be-myagent 운영자 제공 모델: Claude 계열(Opus, Sonnet 등).
- 라벨 검토: Codex·Antigravity 같은 다른 계열 에이전트로 블라인드 교차 검토(EVALUATION_PLAN §6).
- 동료 인터뷰: 하지 않는다. 본인 사용 기록(dogfooding)과 교차 에이전트 검토로 대체한다.

## 다음 Task / 읽을 문서 / 다음 행동
- **T-001 → T-002 → T-003 → T-101…**
- 읽을 문서: AGENTS.md, 이 문서, TASKS.md의 해당 행, PRD의 해당 AC, ARCHITECTURE의 해당 절

## 마지막 갱신 시점
- 2026-12-21(T-002·T-003 작성 후)

## 기반 및 서비스 생명주기 상태
- FOUNDATION A 확인, B 실행(2026-12-21)
- be-myagent 릴리즈 없음(T-108)

## 보안 관련 차단 및 인계
- 적용 절: S2, S3, S6, S7, S8
- 유출 의심 없음
- 가드레일 Task(T-106, T-109, T-110)는 L3 독립 검수가 필수다.

## 선택 운영 상태
- CI: 워크플로 작성(T-003), Actions 실행 미확인. lab fork: 미생성(T-202).
