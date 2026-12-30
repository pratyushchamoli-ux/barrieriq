"""Phase 5 grounded LLM explanation & natural-language parser package."""
from app.llm.client import (
    GeminiLLMClient,
    LLMClient,
    LLMError,
    LLMNotConfiguredError,
    LLMProviderError,
    LLMTimeoutError,
    build_llm_client,
    build_parse_llm_client,
    supports_thinking_budget,
)
from app.llm.explainer import build_template_explanation, generate_explanation
from app.llm.parser import parse_food_description
from app.llm.schemas import ExplanationMode, ExplanationOutput, LLMExtractedParse, ParseRequest, ParseResponse
from app.llm.verifier import VerificationResult, verify_explanation

__all__ = [
    "ExplanationMode",
    "ExplanationOutput",
    "GeminiLLMClient",
    "LLMClient",
    "LLMError",
    "LLMExtractedParse",
    "LLMNotConfiguredError",
    "LLMProviderError",
    "LLMTimeoutError",
    "ParseRequest",
    "ParseResponse",
    "VerificationResult",
    "build_llm_client",
    "build_parse_llm_client",
    "build_template_explanation",
    "generate_explanation",
    "parse_food_description",
    "supports_thinking_budget",
    "verify_explanation",
]
