# 개발 기초 구축 및 재현 가능한 실행 환경
상태: A 확인(2026-12-21) / B 미실행 | 승인: 프로젝트 오너 | 대상 환경: Windows 11 로컬 + GitHub Actions(ubuntu)

## A. 공통 기반 (단계 00)
- **프로젝트**: 신규. 경로 `D:\QA_agent`. Windows 11 Home, 셸은 PowerShell 5.1과 Git Bash. AI 도구는 Claude Code(설계·검증·git), 그 밖의 에이전트는 사용자가 지정한다.
- **Git**: 2.56.1 설치됨. **저장소 미초기화**(T-001, 승인 대기). 원격 없음.
- **확인된 도구(2026-12-21 실측)**

  | 도구 | 버전 | 비고 |
  |---|---|---|
  | Python | 3.12.10 | |
  | Node | 24.22.3 | 이 프로젝트에는 필요 없음 |
  | gh CLI | 2.105.0 | 로그인됨. 기존 토큰 범위가 넓어서(repo, workflow 등) **QA Agent 실행용으로는 별도 fine-grained 읽기 전용 토큰을 발급**(SEC-005) |
  | Docker | 29.10.2 | **데몬 미기동**(Docker Desktop 꺼짐). P3 전에 기동 |
  | uv | 없음 | 사용하지 않음(venv + pip) |
- **문서 진입점**: `AGENTS.md` → `docs/CURRENT_STATE.md`
- **디렉터리 책임**
  - `docs/`: 요구, 설계, 기록
  - `src/`: 코드(P0 이후)
  - `config/`: 정책
  - `tests/`: 테스트
  - `data/`(Git 제외): 원본 저장소, 로그, 실험 출력
  - `evidence-archive/`(Git 제외, 불변): 정답 데이터 원본
- **브랜치 전략**: `main`과 작업 브랜치. 커밋, 푸시, 병합은 사용자 승인 후 진행한다.
- **비밀·외부 전송**
  - 비밀값은 셸 환경변수로만 다룬다. `.env.example`에는 가짜 값만 둔다.
  - 외부 전송은 be-myagent(정제된 pack)와 GitHub API(읽기)뿐이다.
- **승인이 필요한 일**: git init과 원격 생성(T-001), 패키지 설치(T-002), lab fork(T-202), be-myagent 배포(T-108), Docker 볼륨 생성(T-301)

### Windows 저장 경로 정책
- 사용자 환경은 C 드라이브 용량이 부족하므로 D 드라이브를 우선 사용한다. 프로젝트, 다운로드, 신규 개발 도구·SDK, 패키지 캐시, 빌드 산출물, 로컬 DB·컨테이너 데이터, 임시 파일은 도구가 지원하고 안전한 범위에서 D 드라이브에 둔다. 설치·빌드 전에 실제 경로와 여유 공간을 확인한다. C 드라이브를 써야 하거나 D 드라이브를 쓸 수 없으면 이유와 예상 용량을 보고하고 승인받는다. 기존 설치·시스템 파일·데이터를 임의로 옮기거나 지우지 않고, 시스템 전역 설정은 승인 후 바꾼다.
- **실측(2026-12-21)**: C 여유 67G(사용률 70%), D 여유 886G
- **계획 경로**
  - venv `D:\QA_agent\.venv`
  - pip 캐시 `D:\dev-cache\pip`(세션 환경변수 `PIP_CACHE_DIR`)
  - 임시 `D:\dev-tmp`
  - DB 볼륨: Docker Desktop의 D 드라이브 데이터 경로 — 실제 위치를 T-301에서 확인

## B. 기술 확정 후 실행 기반 (T-002에서 실행)
- **승인된 설계**: ARCHITECTURE v0.1, DEC-001~013
- **서비스 구성**: Python 패키지 `qa_agent`(CLI 진입점 `qa-agent`), FastAPI 앱(P3), Jinja2 화면(P4)
- **의존성(승인된 목록, 설치 시 정확한 버전 고정)**
  - 실행: `pydantic`, `httpx`, `defusedxml`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `fastapi`, `uvicorn`, `jinja2`
  - 개발: `pytest`, `ruff`
  - 표준 라이브러리로 대체: `tomllib`(설정), `argparse`(CLI)
  - 목록 밖의 추가는 별도 승인(SEC-006)
- **환경변수 이름(값은 기록하지 않음)**: `QA_GITHUB_TOKEN`, `QA_BEMYAGENT_URL`, `QA_BEMYAGENT_API_KEY`, `QA_DATABASE_URL`(P3), `QA_DATA_DIR`
- **명령, 포트, 최소 실행 경로**: 미정(T-002 실행 후 실제 결과로 기록). API는 127.0.0.1:8100 예정이고, PG는 SUT의 55431·55432와 겹치지 않게 55441 예정.

## C. 기반 완료 확인
- A: 위 실측으로 확인했다(설치나 변경은 없음).
- B: **미실행**(T-002)
- 관련 결정: DEC-001, DEC-008, DEC-009, DEC-012

## 보안 기반
- A
  - 외부 전송 허용 대상은 be-myagent(정제 pack만)와 GitHub API(읽기)뿐이다.
  - 합성 데이터 원칙을 따른다.
  - SUT는 읽기 전용이다.
- B
  - `.gitignore`로 `data/`, `evidence-archive/`, `.env*`(예시 제외), `.venv/`를 제외한다.
  - 커밋 전 비밀값을 스캔한다(T-404에서 도구 승인).
- 키 관리
  - be-myagent API 키는 호출 대상을 `qa-failure-triage` 하나로 제한하고 만료 기간을 설정한다.
  - GitHub 토큰은 fine-grained 읽기 전용이다.

## 선택 운영: CI
- QA Agent 자체 CI(T-003)
  - `push`·`pull_request`, ubuntu, Python 3.12, `ruff` → `pytest --junitxml`
  - artifact 보존 30일(SUT의 7일 소멸 문제를 반복하지 않음)
  - 권한 `contents: read`, 비밀값 사용 없음(be-myagent 실호출은 CI에서 하지 않고 FakeProvider만 사용)
