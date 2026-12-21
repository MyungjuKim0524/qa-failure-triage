# qa-failure-triage

> CI 테스트 증적을 보존하고 결정적으로 판정하며, 실패 원인 후보를 **근거가 검증된 LLM 분석**으로 제시하는 Evidence-driven QA Agent

**상태: 설계 완료, 구현 시작 전 (2026-12-21)**

## 해결하려는 문제
- 실행되지 않은 검증이 "완료"로 기록된다.
- 재시도로 통과한 flaky 테스트가 CI 화면에서 사라진다.
- CI 테스트 증적(JUnit artifact)이 보존 기간이 지나면 사라진다.
- 실패 원인을 찾으려면 노이즈가 많은 로그를 반복해서 읽어야 한다.

근거와 사례: [`docs/planning/IDEA.md`](docs/planning/IDEA.md)

## 설계 원칙
- **Evidence-first**: 판정은 실제 테스트 결과에서만 나온다. 실행되지 않은 검사는 통과가 아니다(`NOT_RUN` → `BLOCKED`).
- **Deterministic-first**: 파싱, 집계, 판정, 비교는 코드로 한다. LLM은 규칙으로 분류되지 않은 실패의 원인 후보만 제시하며 **판정을 바꿀 수 없다**.
- **가드레일 4계층**: 입력(외부 전송 전 개인정보·비밀값 마스킹과 차단), 출력(스키마·근거 실존 검증), 행동(도구·권한 없음), 운영(키·호출 제한)

## 문서
| 문서 | 내용 |
|---|---|
| [현재 상태](docs/CURRENT_STATE.md) | 진행 단계와 다음 작업 |
| [기획서](docs/planning/PROPOSAL.md) · [요구사항](docs/planning/PRD.md) | 기능, 범위, 완료 조건 |
| [기술 설계](docs/engineering/ARCHITECTURE.md) | 구성 요소, LLM 연동 계약, 데이터 모델, 보안 설계 |
| [평가 계획](docs/planning/EVALUATION_PLAN.md) | 사전 등록한 실험 설계와 지표 |
| [의사결정 기록](docs/records/DECISIONS.md) | 기술 선택과 기각 사유 |
| [작업 계획](docs/engineering/TASKS.md) | 단계별 작업과 위험 |

## 개발 방식
[VibeCoding Development Standard v1.3.1](AGENTS.md) 기반의 문서 주도 개발이다. 측정하지 않은 수치는 성과로 기재하지 않는다.
