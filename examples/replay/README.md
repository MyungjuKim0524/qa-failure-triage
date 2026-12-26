# Replay recordings (REPLAY, not a live call)

These files let `qa-agent` run its LLM step **without be-myagent and without a network**
(DEC-018, PRD AC-048). Every result produced from them is a **REPLAY(녹화 응답)**: a
recorded answer to a synthetic pack, not evidence that the LLM works now. Live results
are recorded only as measurements in `docs/records/VERIFICATION.md`.

## Contents
- `recordings/spike-c*.json` (format `qa-agent-replay/1`): answers recorded in the
  T-108 spike (release `v0.2`, model `claude-opus-5-5`, prompt `triage-v1`, 2026-12-22,
  VERIFICATION MEAS-001) for the synthetic packs in `tests/fixtures/packs/`. Only calls
  whose answer passes the output guardrail are kept (c1–c4, c6–c8). c5 (pack-05, HTTP 403
  without body) has no answer and is not recorded.
- Each recording holds only the canonical answer text
  (`outputs[0].outputs[0].results.message.text`) and metadata: source (`spike` or
  `playground`), release, model, prompt version, record time (server message time),
  pack file, the SHA-256 of the payload the guarded path transmits for that pack, HTTP
  status, client latency and the platform guardrail status codes. The full response,
  the echoed pack and session ids are not stored.
- `probes/pack-05-no-injection.json`: pack-05 with only its two injection phrases
  removed. It is an input for the live call that separates the cause of the pack-05
  403, not a recording.

## Run
```powershell
qa-agent llm call --provider replay --pack tests\fixtures\packs\pack-01-product-defect.json --out data\replay-demo
```
The pack is sanitized and serialized as for a live call; the recording is found by
the payload hash and the answer still goes through the output guardrail. A pack
without a recording ends with `REPLAY_NOT_RECORDED` and no network access. pack-01 has
four recordings; they are replayed in record order.

If the pack serialization, the Sanitizer or the prompt contract changes, the payload
hashes no longer match and the recordings must be rebuilt (the tests say so).
