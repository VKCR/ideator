"""The only way to call a model. Every call counts towards the spending cap of its run."""

import os

# Before Pydantic AI is loaded: no banner in the logs, and no daily check for updates online.
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

from llm.client import LLM, CallError  # noqa: E402
from llm.parallel import for_each  # noqa: E402

__all__ = ["LLM", "CallError", "for_each"]
