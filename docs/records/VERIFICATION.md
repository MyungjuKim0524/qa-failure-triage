# 독립 검수 및 측정 기록

상태: 기록 중 | 버전: 0.1 | 담당/승인: Main 기록, 프로젝트 오너 확인

> 기록마다 아래 항목을 채운다: REV-ID / Task·REQ·AC / 기준·대상 커밋, 검수자 역할·세션, 테스트 명령·환경·결과, 문제 위치·근거·영향·심각도, 판정(PASS·REVISE·ASK·STOP), 수정 및 재검증, 보안 검사, CI 증거, 미실시·한계. 해당 없는 항목은 N/A와 이유를 적고, 확인되지 않은 값은 미정으로 남긴다.

## 기록 목록
| REV | Task | 줄기 | L | 판정 경과 | 병합 |
|---|---|---|---|---|---|
| REV-001 | T-103 SafeXml | A | L2 | REVISE → Main 재검증 PASS | PR #14, `801868d` |
| REV-002 | T-201 Collector | C | L2 | PASS(should-fix 2건은 FU-002·003) | PR #15, `33d89cd` |
| REV-003 | T-106 입력 가드레일 | B | L3 | REVISE → REVISE → PASS | PR #16, `60a8865` |
| REV-005 | T-109a LLM Provider·호출 제한·분석 기록 | B | L3 | REVISE → PASS | PR #22, `aed34e9` |
| REV-006 | FU-001 입력 가드레일 후속 수정 | B | L3 | PASS | PR #21, `779300e` |

REV-004는 T-102 재검증 기록용으로 남겨 두었다(별도 기록 PR).

## 공통 조건 (REV-001~003)
- **검수자**: 구현 세션과 분리된 새 서브에이전트 세션(Claude Opus 5.5). 읽기 전용이며 코드 수정, GitHub 코멘트, 외부 전송은 하지 않았다.
- **대상 확인**: 각 검수는 PR head 커밋의 worktree에서 `qa_agent.__file__`가 그 worktree를 가리키는지 먼저 확인했다(FOUNDATION B-2). 잘못된 import 경로는 0건이었다.
- **환경**: Windows 11, Python 3.12.10, `ruff check`, `pytest -q -p no:cacheprovider tests`.
- **통합 확인(Main)**: 병합 전에 세 PR을 임시 worktree에서 함께 병합했다. 충돌 없이 ruff 통과, pytest 307 passed였다. 각 병합 뒤에는 병합된 `main`에서 ruff와 전체 pytest를 다시 실행했다.
- **보안 검사(Main, 병합 전 PR 전체 diff)**: 문구 스캔 0건, 실제 토큰 리터럴 0건(탐지 정규식과 `{{FAKE:…}}` 자리표시자만), 이메일은 예약 도메인만, 사용자 경로는 합성 값만, 개인 식별 정보 0건.

## REV-001 T-103 SafeXml (AC-007)
- **대상**: 기준 `24981d8` → `180dd00`(1차), `ed8be76`(수정).
- **1차 판정 REVISE**(블로커 없음)
  - `parse_xml_file`: 경로에 NUL 문자가 있으면 `ValueError`가 밖으로 나간다. AC-007의 "예외 없이 거부" 위반이다. Main이 재현했다.
  - "크기 초과 파일은 읽지 않는다" 테스트가 구현이 쓰지 않는 `Path.read_bytes`를 막고 있어 퇴행을 잡지 못한다.
  - nit: 금지 import 검사가 하위 패키지를 보지 않는다.
- **수정 및 재검증(Main)**: 3건 모두 반영됐다. 변이 2종을 확인했다. 크기 검사를 제거하면 `test_oversize_file_rejected_without_reading_it`가 실패하고, NUL 예외 처리를 되돌리면 `test_nul_in_path_is_rejected_not_raised`가 실패한다. PR head에서 ruff 통과, pytest 99 passed.
- **확인된 사항**: defusedxml 0.7.1 설치본에서 `forbid_dtd` 등 인자를 확인했다. 결과에 입력 내용·경로·URI가 없다. NOT_RUN 매핑은 동결 계약(`CheckStatus.NOT_RUN`, `evidence_unreadable`)을 그대로 쓴다.
- **병합 후**: `main` `801868d`에서 ruff 통과, pytest 178 passed. push CI run `50786631131` success.
- **미실시**: 줄기 보고의 변이 7건·2건은 재현하지 않았다. Linux 특수 파일 경로는 확인하지 않았다.

## REV-002 T-201 Collector·RawStore·verify-archive·DiffSource (AC-001~004)
- **대상**: 기준 `24981d8` → `daacd2a`.
- **판정 PASS**(블로커 없음)
  - AC-001: 실제 백업 artifact를 가짜 GitHub로 재수집하니 artifact 5개의 sha256이 백업과 같았다. 테스트는 skip 없이 실행됐다.
  - AC-002: 재수집 시 created·replaced가 0이다. "DB 행 수"는 T-302 범위다.
  - AC-003: 수집 쪽만 확인했다. NOT_RUN 판정은 T-104 범위다.
  - AC-004: 1바이트 변조 시 rc=1과 `MISMATCH`, MANIFEST가 없으면 rc=2다.
  - `evidence-archive`: 검수 후에도 MANIFEST 검증 145개가 OK였다.
  - 토큰: 환경변수에서만 읽고, repr·오류 메시지에 값이 없다.
  - 테스트는 MockTransport만 쓴다.
- **should-fix**: FU-002(만료 신호를 디스크 목록에 의존), FU-003(대소문자만 다른 경로 중복). 둘 다 검수자가 임시 디렉터리에서 재현했다. 경미 3건은 FU-004.
- **병합 후**: `main` `33d89cd`에서 ruff 통과, pytest 133 passed. push CI run `50783549664` success.
- **미실시**: 실제 GitHub API 동작(만료 artifact가 목록에 남는지, 로그 410, 리다이렉트 형식). 첫 실호출은 승인 후 한다.

## REV-003 T-106 입력 가드레일 (AC-034, AC-035, AC-037, L3)
- **대상**: 기준 `24981d8` → `1f0c013`(1차), `18d0cc8`(2차), `02a286b`(3차).
- **1차 REVISE**
  - blocker: 따옴표 안 비밀번호가 공백·`,`·`;`에서 끊겨 뒷부분이 남는다.
  - should-fix:
    - `Authorization: token <값>`의 값이 남는다.
    - 공백이 든 Windows 사용자 이름의 성이 남는다.
    - 비밀 환경변수 값의 인코딩 변형이 부족하다.
    - 약한 Sanitizer를 주입하면 잔여 검사가 무력화된다.
  - 잔여 검사가 같은 탐지기를 다시 돌리기 때문에 부분 마스킹이 "잔여 0건"으로 통과해 전송됐다.
  - 4종은 Main이 재현했다.
- **2차 REVISE**
  - 1차 지적과 nit은 모두 수정됐다.
  - 새 누출 2건이 나왔다: 키 이름에 접두가 붙은 경우(`HTTP_AUTHORIZATION=Token …`, `headers[Authorization]=token …`)와, 공백이 든 이름 뒤에 64자 넘는 문장이 이어지는 경우다.
  - 두 건 모두 `guarded_send`에서 실제 전송됐다. Main이 재현했다.
- **3차 PASS**
  - 의도한 수정 3건(AUTH_HEADER, 사용자 경로, PHONE 과마스킹)을 확인했다.
  - 같은 계열 변형 20여 종을 확인했다(Proxy-Authorization, JSON 이스케이프, PowerShell 해시 테이블 등).
  - 이전 수정의 회귀는 없었다. 삭제되거나 약화된 테스트·코퍼스 사례도 없었다.
  - Main도 지난 누출 사례를 직접 재실행해 마스킹을 확인했다.
- **AC**:
  - AC-034: 코퍼스 전부 마스킹되고, 모든 종류에 정상·변형 사례가 있다.
  - AC-035: 잔여 탐지나 Sanitizer 예외가 있으면 MockTransport 요청 0회로 `BLOCKED_BY_GUARDRAIL`. 감사 기록이 실패해도 전송하지 않는다.
  - AC-037: 감사 기록에 시각·릴리즈·결정·SHA-256·크기·건수만 있고 본문은 없다.
- **성능**: 3차 검수자가 새 정규식을 겨냥한 12,000자 적대 입력 25종을 돌렸고, 최악 0.050초였다. 1차 보고의 "48,000자 0.1초 이하" 주장은 특정 입력에서 0.6초로 측정되어 맞지 않았다(12,000자 상한에서는 문제없음). 이후 `_covered`를 이분 탐색으로 바꿨다.
- **병합 후**: `main` `60a8865`에서 ruff 통과, pytest 363 passed. push CI run `50789749871` success.
- **남은 경미 사항**: FU-001.
- **범위 밖 한계**: 대문자로 바뀐 비밀값, 이중 URL 인코딩(DEC-021).
- **미실시**: 실제 be-myagent 전송 경로(T-109a 범위), 실제 CI 로그에서의 재현율.

## 공통 조건 (REV-005·006)
- **검수자**: 구현 세션과 분리된 새 대화형 세션(Claude Opus 5.5). 읽기 전용이며 코드 수정, GitHub 코멘트, 외부 전송은 하지 않았다. REV-005의 재검증은 같은 Task의 국소 수정이라 같은 검수 세션에서 이어서 했다.
- **대상 확인**: 검수 대상 커밋마다 detached worktree와 별도 venv를 만들었다. `qa_agent.__file__`가 그 worktree를 가리키는지 먼저 확인했고, 잘못된 import 경로는 0건이었다(FOUNDATION B-2).
- **환경**: Windows 11, Python 3.12.10, httpx 0.29.0, `ruff check`, `ruff format --check`, `pytest -q -p no:cacheprovider tests`.
- **탐침·변이**: 탐침 스크립트는 저장소 밖 임시 디렉터리에서 실행했다. 변이 시험은 임시 통합 worktree에서 한 번에 하나씩 적용하고 되돌렸다. 시험 후 `git status`에 변경이 없음을 확인했다.
- **통합 확인**: `main` `e1daa74`에 FU-001(`224dad7`)과 T-109a(`ad39502`)를 함께 병합했다. 충돌 없이 ruff 통과, pytest 564 passed였다.
- **보안 검사(추가된 줄 전체)**: 실제 토큰 형식 0건, 예약 도메인이 아닌 이메일 0건, 개인 식별 정보 0건. 사용자 경로는 기존 합성 값(`C:\\Users\\Fixture …`)뿐이다. 커밋 작성자는 noreply다.
- **병합 전 보안 검사(Main, 세 브랜치의 추가된 줄)**: 문구 스캔 0건, 실제 토큰 형식 0건, 비예약 이메일 0건, 사용자 경로는 합성 값만, 커밋 작성자 noreply.
- **병합(Main, 2026-12-22)**: PR #21(FU-001, `779300e`) → PR #22(T-109a, `aed34e9`) 순서. PR CI는 둘 다 success(run `51076952037`, `51076999238`).
- **병합 후**: `main` `aed34e9`에서 ruff 통과, pytest 564 passed(전용 venv, `qa_agent.__file__`이 검수 worktree를 가리킴). push CI run `51077184235`(`779300e`), `51077247770`(`aed34e9`) success.

## REV-005 T-109a LLM Provider·호출 제한·분석 기록 (AC-021, AC-022, AC-025, AC-039, AC-040, L3)
- **대상**: 기준 `b74d990` → `edccb8a`(1차), `ad39502`(수정).
- **1차 판정 REVISE**(블로커 없음)
  - R1: LLM 테스트 3개 파일이 `from conftest import …`를 써서 테스트 수집 결과가 실행 순서에 따라 달라진다. `pytest tests/unit/llm tests/unit/guardrails`는 3 errors였다(`guardrails`의 `conftest`로 연결됨). 전체 실행은 알파벳 순서 덕분에 통과했다.
  - R2: `BeMyAgentProvider.transmit`는 "HTTP 문제로 예외를 내지 않는다"는 계약을 어겼다. HTTP 200의 깨진 gzip 본문은 `httpx.DecodingError`, 깊게 중첩된 JSON 본문은 `RecursionError`로 밖에 나왔다. analyzer가 이를 `PROVIDER_ERROR`로 받아 안전 쪽으로 실패했지만 분류가 맞지 않았다.
  - R3: `parse_triage_output`도 깊은 중첩 텍스트에서 `None` 대신 `RecursionError`를 냈다(analyzer 결과는 `VALIDATOR_ERROR`). T-110 Validator가 이 함수를 그대로 쓴다.
  - 세 건 모두 검수자가 MockTransport로 재현했다.
- **1차에서 확인된 사항**
  - 전송 경로는 `guarded_send` 하나뿐이다. 정적 검사가 있고, 우회하는 변이를 넣으면 테스트가 실패한다.
  - 감사 기록 쓰기가 실패하면 전송 0회에 예외가 난다.
  - 단일 대상 변이 16종(재시도 횟수 3종, 분당 슬롯 제거, 동시성 잠금 제거, 빈 Sanitizer, 가드 우회, 클러스터 상한 제거, 검증기 예외 시 수용, 리다이렉트 따라가기, repr에 키 노출, 안내문을 정상으로 처리, 상한 70 허용, 백오프 제거, FU-001 2종)을 테스트가 모두 잡았다.
- **수정 및 재검증 PASS**(`ad39502`)
  - R1: 공용 상수와 헬퍼를 `tests/unit/llm/llm_fixtures.py`로 옮겼고, `conftest`를 이름으로 import하면 실패하는 테스트를 추가했다. 정순, 역순, 파일만 섞은 실행, `tests/unit`, `tests` 모두 통과했다.
  - R2: 요청을 스트리밍으로 보내고 2xx일 때만 상태 코드를 안 상태에서 본문을 읽는다.
    - 깨진 gzip은 `INVALID`/`BODY_UNDECODABLE`, 깊은 중첩은 `INVALID`/`BODY_NOT_JSON`이다.
    - 본문을 읽다가 시간이 초과되면 `TIMEOUT`(상태 200), 연결이 끊기면 `TRANSIENT`, 그 밖의 httpx 오류는 `FATAL`/`REQUEST_ERROR`다.
    - 검수자가 실제 스트림 응답으로 확인한 결과, 429·503은 본문을 읽지 않은 채 `TRANSIENT`이고 Retry-After 7초를 지킨다.
  - R3: `RecursionError`에서 `None`을 돌려준다. analyzer 결과는 `PROVIDER_INVALID`/`NOT_TRIAGE_JSON`이다.
  - 테스트 8개가 추가됐고, 삭제되거나 약해진 테스트·assert는 0건이다. 변경 경로는 `src/qa_agent/llm/`과 `tests/unit/llm/`뿐이다.
  - fix head에서 ruff 통과, llm 폴더 포맷 통과, pytest 475 passed.
  - 변이 21종(1차 16종 + 수정 3건을 되돌리는 5종)을 모두 잡았다. 리다이렉트 변이도 잡혀서, 스트리밍 전송에서도 `follow_redirects=False`가 유지된다.
- **AC**
  - AC-021: 스키마에 맞는 응답은 `ACCEPTED`로 기록된다. 근거 실존·값 집합 검사는 T-110 Validator 범위다.
  - AC-022: 2xx인데 답이 아닌 응답(안내문, JSON 아님, 응답 경로 없음, 스키마 위반)은 `PROVIDER_INVALID`이고 1회 재시도한다. 이후에도 실패하면 `TO_INVESTIGATE`다. HTTP 200 안내문 사례는 끝까지 실행하는 테스트가 있다.
  - AC-025: 시도마다 provider, release, prompt 버전, input_hash(전송 감사와 같은 SHA-256), HTTP 상태, 지연시간, 결과, 사유가 `analysis.jsonl`에 남는다.
  - AC-039: 키 문자열이 분석 기록, 전송 감사, repr, stdout·stderr, 로그 캡처, 전송 본문 어디에도 없다. 키가 든 응답 본문과 예외 메시지로도 시험했다.
  - AC-040: 동시성 1(시도 전체에 잠금), 분당 상한 기본 20(70 이상 거부), 429·408·5xx·연결 오류는 지수 백오프 최대 3회(Retry-After 반영, 상한 60초), 타임아웃 1회 재시도, 실행당 클러스터 상한 20이다.
- **기록 사항(조치 불필요)**
  - T-110 전에는 `ACCEPTED` 출력이 개인정보 재검사(PRIV-003) 없이 `analysis.jsonl`에 저장된다. T-110이 실제 호출(T-109b)보다 먼저 들어가는 순서라 실제 응답에는 해당하지 않는다.
  - `TriageAnalyzer(environ={})`를 넘기면 비밀 환경변수 값 마스킹이 꺼진다. 테스트용 연결점이므로 T-112 CLI는 기본값(`None`)을 써야 한다.
  - 응답 크기 상한(1MB)은 본문을 다 읽은 뒤에 검사한다. 압축을 풀면 50MB가 되는 응답은 0.67초 만에 `BODY_TOO_LARGE`로 거부됐다.
  - 감사·분석 기록 쓰기가 실패하면 `analyze`가 예외를 낸다(안전 쪽). 호출하는 쪽(T-112)이 처리해야 한다.
- **미실시**: 실제 be-myagent 응답 형식과 세션 동작(T-108 스파이크, T-109b), 여러 스레드에서의 실측(잠금은 단위 테스트로만 확인).

## REV-006 FU-001 입력 가드레일 후속 수정 (T-106 REV-003 후속, AC-034, L3)
- **대상**: 기준 `b74d990` → `224dad7`.
- **판정 PASS**(블로커 없음)
  - ① 따옴표로 감싼 authorization 키 뒤에 `,` 구분자를 허용했다(튜플·리스트 형태, bytes, JSON 이스케이프, 값이 다음 줄에서 시작하는 경우).
  - ② 문자 뒤의 `.` 다음에 오는 번호(`Tel.`, `No.`)를 탐지한다. 숫자 뒤의 `.`(소수)만 막는다.
  - ③ 가드레일 파일 3개에 `ruff format`을 적용했다. 남은 미포맷 6개는 줄기 C의 `collect` 파일이다.
  - 새 코퍼스 변형 5건은 `main` 코드에서는 전부 누출되고 이 브랜치에서는 전부 마스킹된다(검수자 재실행). 새 유지 사례 2건(따옴표 없는 authorization 단어, 소수)은 바뀌지 않는다.
  - 완화 없음: 전화번호 시작 조건은 막는 경우만 줄어서 이전보다 더 많이 가린다. 기존 `:`·`=` 구분자도 그대로다. 삭제되거나 약해진 테스트·코퍼스 사례는 없다.
  - 성능: 새 정규식을 겨냥한 12,000자 적대 입력 8종에서 최악 0.035초였다.
  - 변이 2종(`,` 구분자 제거, 전화번호 `.` 조건 되돌리기)을 테스트가 잡았다.
  - PR head에서 ruff 통과, pytest 373 passed.
- **남은 경미 사항(백로그 후보)**: 유니코드 따옴표(`“authorization”, “token X”`), 백틱, `;`로 구분한 쌍은 아직 값이 남는다. `token`·자체 방식 값에만 해당하고 Bearer·Basic은 BEARER 탐지기가 잡는다. 값 문자열 안에 줄바꿈이 든 인위적 형태도 남는다.
- **미실시**: 실제 CI 로그에서의 재현율.

## 병렬 실행 지표 (DEC-014, 줄기 A·B·C 첫 Task)
시각은 2026-12-21 KST이고 GitHub PR 기록 기준이다. 줄기 세션의 시작 시각은 기록하지 않아 구현 소요 시간은 미정이다.

| 줄기 | Task | PR 생성 | 병합 | 검수 회차 | 수정 커밋 |
|---|---|---|---|---|---|
| A | T-103 | 18:33 | 20:05 | 1 + Main 재검증 | 1 |
| B | T-106 | 18:49 | 20:23 | 3 | 2 |
| C | T-201 | 18:41 | 19:46 | 1 | 0 |

- 병합 충돌: 0건(세 PR 동시 병합 시험 포함)
- 계약(`domain`) 변경: 0건
- 잘못된 import 경로 검출: 0건
- 줄기 보고와 재검증 결과의 불일치: 3건
  - T-103: "크기 초과 파일은 읽지 않음" 테스트의 효력
  - T-106: 코퍼스 "전부 마스킹"이 실제 누출 형태를 포괄하지 못함
  - T-106: 48,000자 성능 주장
- 검수 대기 지연: 독립 검수 중 사용량 한도로 약 1회 중단 후 재개. 소요 시간은 측정하지 않았다.
- 측정하지 않은 단축 효과는 주장하지 않는다.
