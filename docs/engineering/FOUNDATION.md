# 개발 기초 구축 및 재현 가능한 실행 환경
상태: A 확인(2026-12-21) / B 실행(2026-12-21, T-002) / CI 성공(T-003, run 50744444569) | 승인: 프로젝트 오너 | 대상 환경: Windows 11 로컬 + GitHub Actions(ubuntu)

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
  - DB 볼륨: Docker named volume `qa-agent-pg`. Docker Desktop 데이터 경로가 `D:\DockerData\DockerDesktopWSL`(D 드라이브, 2026-12-26 확인)이라 볼륨도 D에 있다(DEC-040)

## B. 기술 확정 후 실행 기반 (T-002에서 실행)
- **승인된 설계**: ARCHITECTURE v0.1, DEC-001~013
- **서비스 구성**: Python 패키지 `qa_agent`(CLI 진입점 `qa-agent`), FastAPI 앱(P3), Jinja2 화면(P4)
- **의존성(승인된 목록, 설치 시 정확한 버전 고정)**
  - 실행: `pydantic`, `httpx`, `defusedxml`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `fastapi`, `uvicorn`, `jinja2`
  - 개발: `pytest`, `ruff`
  - 표준 라이브러리로 대체: `tomllib`(설정), `argparse`(CLI)
  - 목록 밖의 추가는 별도 승인(SEC-006)
- **환경변수 이름(값은 기록하지 않음)**: `QA_GITHUB_TOKEN`, `QA_BEMYAGENT_URL`, `QA_BEMYAGENT_API_KEY`, `QA_DATABASE_URL`(P3), `QA_DATA_DIR`
  - `QA_PG_PASSWORD`: compose 전용이다. 볼륨을 처음 만들 때만 적용된다. 바꾸면 `QA_DATABASE_URL`도 함께 바꾼다.
  - `QA_DATABASE_URL` 안의 비밀번호(그리고 사용자명·DB 이름·query 값)의 특수문자는 반드시 퍼센트 인코딩한다: `@`→`%40`, `/`→`%2F`, `?`→`%3F`, `:`→`%3A`, `#`→`%23`, `[`·`]`→`%5B`·`%5D`, `%`→`%25`. 인코딩하지 않은 `@`(원문에 `@`가 2개 이상)나 사용자명이 파싱되지 않는 `@`는 `DatabaseUrlError`로 거부된다. alembic online·offline(`--sql`)은 exit 1이고, pytest는 skip이 아니라 fixture ERROR다. 메시지에 URL은 나오지 않는다.
  - `QA_DATABASE_URL`을 넣은 채로 pytest `-l`/`--showlocals`를 쓰지 않는다. traceback 지역변수에 원문 URL이 출력된다(기본 옵션·CI에는 없음).
- **고정된 버전(2026-12-21 실제 설치, `pyproject.toml`에 `==` 고정)**: pydantic 2.14.4, httpx 0.29.0, defusedxml 0.7.1, sqlalchemy 2.1.10, alembic 1.20.1, psycopg[binary] 3.3.10, fastapi 0.168.3, uvicorn 0.58.0, jinja2 3.1.6 / 개발: pytest 9.2.0, ruff 0.17.8. 전이 의존성은 pip가 함께 설치(예: starlette 1.11.2, opentelemetry-api 1.46.2). 전이 의존성은 고정하지 않았다(락 파일은 미도입).
- **명령(PowerShell, 세션 환경변수는 매 세션 설정)**
  ```powershell
  New-Item -ItemType Directory -Force D:\dev-cache\pip, D:\dev-tmp
  $env:PIP_CACHE_DIR='D:\dev-cache\pip'; $env:TMP='D:\dev-tmp'; $env:TEMP='D:\dev-tmp'
  python -m venv D:\QA_agent\.venv
  D:\QA_agent\.venv\Scripts\python.exe -m pip install -e ".[dev]"
  D:\QA_agent\.venv\Scripts\ruff.exe check .
  D:\QA_agent\.venv\Scripts\pytest.exe --junitxml=reports/junit.xml
  D:\QA_agent\.venv\Scripts\qa-agent.exe --help
  ```
- **포트**: API는 127.0.0.1:8100 예정(미기동). PG는 `127.0.0.1:55441`이다. 컨테이너는 `qa-agent-postgres`, compose 프로젝트는 `qa-agent`(고정, 모든 worktree 공용), 이미지는 `postgres:17`이다. 볼륨은 named volume `qa-agent-pg`(이름 고정, 컨테이너 `/var/lib/postgresql/data`)다(DEC-040, bind mount 제안값 `D:/dev-data/qa-agent-pg`는 쓰지 않음).
- **PostgreSQL 재현 명령(T-301, 저장소 루트, venv)**
  ```
  docker compose config -q
  docker start qa-agent-postgres            # 또는 docker compose up -d (같은 프로젝트 qa-agent)
  docker inspect -f '{{.State.Health.Status}}' qa-agent-postgres   # healthy
  alembic upgrade head && alembic current && alembic check         # 0001 (head) / No new upgrade operations detected.
  pytest tests/unit/store                   # DB 없음: 81 passed, 5 skipped (QA_DATABASE_URL not set)
  QA_DATABASE_URL=postgresql+psycopg://qa:<로컬 개발 값>@127.0.0.1:55441/qa_agent pytest tests/unit/store   # 86 passed. CREATEDB 권한 필요
  QA_DATABASE_URL=postgresql+psycopg://qa:<로컬 개발 값>@127.0.0.1:55441/<임시 DB> qa-agent db rebuild --backup evidence-archive --run <id>   # T-302
  QA_DATABASE_URL=... qa-agent db rebuild --store <RawStore root> [--analysis-log <analysis.jsonl> ...]   # exit 0 전부, 1 일부 run 실패, 2 사용·환경 오류. QA_DATABASE_URL이 없으면 개발 DB qa_agent에 쓴다
  docker stop qa-agent-postgres             # 또는 docker compose stop. down·down -v 금지(DEC-008). 어느 worktree의 down도 공용 컨테이너를 지운다
  ```
  - 모델=마이그레이션 비교와 잘못된 URL 자식 pytest(약 16초)는 DB 없이 돈다. pytest 전체는 DB 없음 3105 passed·5 skipped, DB 있음 3110 passed다(T-301 수정 2회차, Windows). CI는 DB 없이 돈다.
  - 통합 테스트 skip 사유: `QA_DATABASE_URL not set`(미설정), `PostgreSQL authentication failed for <가린 URL> (password authentication failed): check the QA_DATABASE_URL credentials`(인증 실패, 서버 문구로 판별. psycopg가 sqlstate를 주면 괄호는 `(invalid_password, 28P01)`), `PostgreSQL not reachable at <가린 URL> (<예외 종류>)`(접속 불가·없는 DB·SSL·timeout 등), `cannot create a scratch database (…)`(권한). 잘못된 URL은 skip이 아니라 오류다. 인증 판별은 서버 `lc_messages`가 영어라는 전제에 기댄다.
  - 정리: 통합 테스트가 중단되면 `SELECT datname FROM pg_database WHERE datname ~ '^qa_agent_[tr]30[0-9]_'`로 남은 임시 DB를 확인하고, `DROP DATABASE "<이름>" WITH (FORCE)`로 지운다(개발 DB `qa_agent` 제외). pg_dump 17의 `\restrict` 토큰은 실행마다 바뀌므로 스키마 비교에서는 그 줄을 뺀다. pytest 전체는 T-302 뒤 DB 없음 3404 passed·24 skipped, DB 있음 3428 passed다.

### B-2. 병렬 작업 공간(git worktree) — DEC-014, TASKS §병렬 실행 묶음
줄기(A·B·C·D)마다 별도 worktree와 **별도 venv**를 쓴다. 메인 폴더의 venv는 `D:\QA_agent\src`를 가리키는 editable 설치라서, worktree에서 그 venv를 쓰면 **엉뚱한 코드를 테스트하고도 통과**한다.
```powershell
# 1회: 메인 venv의 설치 결과를 제약 파일로 고정(전이 의존성 버전을 줄기 간에 일치시킴)
$env:PIP_CACHE_DIR='D:\dev-cache\pip'; $env:TMP='D:\dev-tmp'; $env:TEMP='D:\dev-tmp'
D:\QA_agent\.venv\Scripts\python.exe -m pip freeze --exclude-editable | Out-File -Encoding utf8 D:\dev-tmp\qa-constraints.txt

# 줄기마다(예: A): worktree, venv, 설치
git -C D:\QA_agent worktree add D:\QA_agent_wt\stream-a -b s-a/start main
python -m venv D:\QA_agent_wt\stream-a\.venv
D:\QA_agent_wt\stream-a\.venv\Scripts\python.exe -m pip install -c D:\dev-tmp\qa-constraints.txt -e "D:\QA_agent_wt\stream-a[dev]"

# 필수 확인(통과하지 못하면 중단): import 위치가 이 worktree여야 한다
D:\QA_agent_wt\stream-a\.venv\Scripts\python.exe -c "import qa_agent; print(qa_agent.__file__)"
```
- **통과 조건**: 출력 경로가 `D:\QA_agent_wt\stream-a\src\...`로 시작한다. 메인 폴더 경로이면 `STOP`.
- `evidence-archive/`는 읽기 전용이며 절대 경로로만 읽는다(worktree에는 없다). 테스트와 CI는 `tests/fixtures`의 축소 복사본만 쓴다. 보관본 전체를 쓰는 실행(T-112 실제 5건 등)은 로컬 통합 실행으로 하고 VERIFICATION에 기록한다. CI에서 skip으로 대체하지 않는다.
- worktree 정리: 줄기가 끝나면 `git worktree remove D:\QA_agent_wt\stream-a`(승인 후). 삭제 전 미병합 브랜치가 없는지 확인한다.

## C. 기반 완료 확인
- A: 위 실측으로 확인했다(설치나 변경은 없음).
- B: **실행**(T-002, 2026-12-21). 실제 결과:
  - `pip install`(승인 목록 11종 + 전이 의존성) 성공, `pip check`: No broken requirements found
  - `ruff check .`: All checks passed
  - `pytest --junitxml=reports/junit.xml`: 15 passed
  - `qa-agent --help`: 사용법 출력, exit 0
  - 저장 위치: venv·pip 캐시·임시 모두 D. 작업 후 C 여유 66.5GB(작업 전 67GB, Python 설치 자체는 기존 C 경로의 기존 설치)
  - Actions: run 50744444569 success(ubuntu, Python 3.12, 26초), artifact `junit` 존재
  - 미검증: Linux에서의 설치. 컨테이너 기동은 T-301에서 확인했다(REV-028·030·032)
- 끝까지 실행 재현(T-112, DEC-039; 후속 FU-016·T-303):
  - 분석: `.venv\Scripts\qa-agent.exe analyze --run-dir D:\QA_agent\evidence-archive\runs\<run id> --out D:\dev-tmp\<새 폴더> [--llm none|fake] [--compare-base D:\QA_agent\evidence-archive\runs\<base run id>]` — 네트워크 없음(기본 `--llm none`, `--diff-source none`). `--out`은 아직 없거나 빈 폴더여야 한다. 쓴 폴더, run 폴더의 root와 그 안, Git 작업 트리(`data/` 제외), `evidence-archive` 아래는 거부된다(exit 2, 폴더를 만들지 않음). 종료 코드 0 리포트 씀, 1 분석 불가·증적 무결성 위반(`evidence integrity failed: <rel>`, `report.md` 미생성, FU-016)·예상 밖 오류(형식 이름만), 2 사용 오류.
  - 단독 비교(T-303, DEC-051): `.venv\Scripts\qa-agent.exe compare --base-dir D:\QA_agent\evidence-archive\runs\<base run id> --target-dir D:\QA_agent\evidence-archive\runs\<target run id> --out D:\dev-tmp\<새 폴더>` — `comparison.json`·`comparison.md` 생성(오프라인, 두 run 모두 `RawStore` 무결성 검증).
  - 보관본 테스트는 `QA_EVIDENCE_ARCHIVE`(기본 `D:\QA_agent\evidence-archive`)가 없으면 skip. 합성 run은 `tests\unit\report\run_folders.py`의 `make_backup(root, failing_spec())`로 만든다(MANIFEST LF).
- 관련 결정: DEC-001, DEC-008, DEC-009, DEC-012

## 보안 기반
- A
  - 외부 전송 허용 대상은 be-myagent(정제 pack만)와 GitHub API(읽기)뿐이다.
  - 합성 데이터 원칙을 따른다.
  - SUT는 읽기 전용이다.
- B
  - `.gitignore`로 `data/`, `evidence-archive/`, `.env*`(예시 제외), `.venv/`를 제외한다.
  - 커밋 전 비밀값을 스캔한다(T-404에서 도구 승인).
  - 의존성 검사(2026-12-28, DEC-049): `pip-audit 2.10.1`을 저장소 밖 venv에만 설치해 쓴다(프로젝트 의존성 아님). 재현 명령은 VERIFICATION SCAN-001
- 키 관리
  - be-myagent API 키는 호출 대상을 `qa-failure-triage` 하나로 제한하고 만료 기간을 설정한다.
  - GitHub 토큰은 fine-grained 읽기 전용이다.

## 선택 운영: CI
- QA Agent 자체 CI(T-003, BL-018)
  - `push`·`pull_request`, ubuntu, Python 3.12, `ruff` → `pytest --junitxml`, `timeout-minutes: 15`(PR #115)
  - artifact 보존 30일(SUT의 7일 소멸 문제를 반복하지 않음)
  - 권한 `contents: read`, 비밀값 사용 없음(be-myagent 실호출은 CI에서 하지 않고 FakeProvider만 사용)
