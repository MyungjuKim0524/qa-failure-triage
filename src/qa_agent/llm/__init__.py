"""LLM adapter (T-109a, T-109b): provider contract, be-myagent, fake and replay providers,
call limits, and the triage analyzer, which is the only path from an Evidence Pack to a
provider and always applies the output guardrail (T-110) to answers."""

from qa_agent.llm.analysis import (
    AnalysisRecord,
    ClusterAnalysis,
    JsonlAnalysisLog,
    ReplyObserver,
    TriageAnalyzer,
    Validation,
    parse_triage_output,
    schema_validator,
)
from qa_agent.llm.bemyagent import BeMyAgentProvider, ProviderConfigError
from qa_agent.llm.fake import FakeProvider
from qa_agent.llm.limits import CallLimiter, backoff_delay
from qa_agent.llm.provider import (
    PROMPT_VERSION,
    LLMProvider,
    PlatformGuardrail,
    ProviderReply,
    ReplyKind,
    ResponseDiagnostics,
)
from qa_agent.llm.replay import (
    REPLAY_LABEL,
    Recording,
    ReplayError,
    ReplayProvider,
    load_recordings,
    payload_sha256,
)

__all__ = [
    "PROMPT_VERSION",
    "REPLAY_LABEL",
    "AnalysisRecord",
    "BeMyAgentProvider",
    "CallLimiter",
    "ClusterAnalysis",
    "FakeProvider",
    "JsonlAnalysisLog",
    "LLMProvider",
    "PlatformGuardrail",
    "ProviderConfigError",
    "ProviderReply",
    "Recording",
    "ReplayError",
    "ReplayProvider",
    "ReplyKind",
    "ReplyObserver",
    "ResponseDiagnostics",
    "TriageAnalyzer",
    "Validation",
    "backoff_delay",
    "load_recordings",
    "parse_triage_output",
    "payload_sha256",
    "schema_validator",
]
