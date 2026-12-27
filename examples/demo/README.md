# 데모 출력 (합성 run, 2026-12-28)

`qa-agent analyze`가 **합성 실패 run 9000001** 하나를 두 번 분석한 출력이다. run은 테스트 도우미(`tests/unit/report/run_folders.py`)가 만든 합성 데이터라 실제 CI 로그나 개인정보가 없다.

| 폴더 | 명령 | LLM |
|---|---|---|
| `offline/` | `analyze --llm none` | 없음(네트워크 없음) |
| `live/` | `analyze --llm bemyagent --release-version v0.2` | be-myagent v0.2(`claude-opus-5-5`, `triage-v1`) **실시간 호출 1회** |

## 무엇을 보면 되나
- **판정은 LLM과 무관하다**: 두 `report.md`의 1~3절(판정·미실행/불안정·결정적 사실)은 글자 하나까지 같다. 판정 `FAIL`은 규칙이 정했고 LLM 결과는 4절에만 들어간다.
- **근거가 부족하면 기권한다**: 합성 run에는 base 커밋과 변경 파일이 없다. 모델은 실패 원인(기대값 `draft` 대 실제값 `saved`)을 짚었지만, 제품 결함과 테스트 결함을 가를 근거가 없다고 보고 `TO_INVESTIGATE`·`LOW`로 답했다. 출력 가드레일은 이 답을 통과시켰다(`ACCEPTED`, HTTP 200, 7,155ms).
- **전송 감사**: `live/logs/transmission-audit.jsonl`에는 보낸 pack의 해시·크기(927자)·마스킹 수·잔여 탐지 0·`ALLOWED`가 남고, 주소와 키는 남지 않는다.

## 주의
- `live/`는 녹화 당시 한 번의 실시간 응답이다. 같은 명령을 다시 돌려도 같은 답이 나온다는 보장은 없다. be-myagent 릴리즈는 평가·데모 기간에만 배포했다.
- 출력 파일의 `recorded_at`은 UTC다.
- 공개 전에 출력 폴더에서 URL 호스트, 릴리즈 주소 형식, API 키 헤더, 토큰 패턴, 사용자 경로, 메일 주소를 검사했고 모두 0건이었다.
- 성능 수치는 이 예시가 아니라 [결과 문서](../../docs/records/RESULTS.md)를 본다.
