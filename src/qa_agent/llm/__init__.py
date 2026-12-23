"""LLM adapter (T-109a): provider contract, be-myagent and fake providers, call limits,
and the triage analyzer, which is the only path from an Evidence Pack to a provider and
always applies the output guardrail (T-110) to answers."""

from qa_agent.llm.analysis import (
    AnalysisRecord,
    ClusterAnalysis,
    JsonlAnalysisLog,
    TriageAnalyzer,
    Validation,
    parse_triage_output,
    schema_validator,
)
from qa_agent.llm.bemyagent import BeMyAgentProvider, ProviderConfigError
from qa_agent.llm.fake import FakeProvider
from qa_agent.llm.limits import CallLimiter, backoff_delay
from qa_agent.llm.provider import PROMPT_VERSION, LLMProvider, ProviderReply, ReplyKind

__all__ = [
    "PROMPT_VERSION",
    "AnalysisRecord",
    "BeMyAgentProvider",
    "CallLimiter",
    "ClusterAnalysis",
    "FakeProvider",
    "JsonlAnalysisLog",
    "LLMProvider",
    "ProviderConfigError",
    "ProviderReply",
    "ReplyKind",
    "TriageAnalyzer",
    "Validation",
    "backoff_delay",
    "parse_triage_output",
    "schema_validator",
]
