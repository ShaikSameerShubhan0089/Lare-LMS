"""AI client for the orchestration service.

Re-exports the platform's single provider-agnostic client (lare_common.ai), so
this service shares the same providers, retries and per-user daily AI quota as
every other service instead of keeping its own copy.
"""
from lare_common.ai import AIResult, StubClient, _Base, build_client  # noqa: F401
