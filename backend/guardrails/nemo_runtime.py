
import os
from functools import lru_cache
from pathlib import Path

from nemoguardrails import Guardrails, RailsConfig
from nemoguardrails.rails.llm.options import RailStatus, RailType

from backend.core.config import settings


CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


class GuardrailBlockedError(Exception):
    """Raised when a NeMo rail blocks content."""


@lru_cache(maxsize=1)
def get_nemo_guardrails() -> Guardrails:
    """
    Load NeMo configuration and create one reusable Guardrails instance.
    """

    os.environ.setdefault("GROQ_API_KEY", settings.GROQ_API_KEY)

    config = RailsConfig.from_path(str(CONFIG_DIR))

    rails = Guardrails(
        config,
        use_iorails=True,
        require_iorails=True
    )

    return rails


async def _run_rails(text: str, rail_type: RailType) -> str:
    """
    Execute the requested NeMo rail and return processed content.
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Text must be a non-empty string")

    rails = get_nemo_guardrails()

    role = "user" if rail_type == RailType.INPUT else "assistant"

    result = await rails.check_async(
        messages=[
            {
                "role": role,
                "content": text
            }
        ],
        rail_types=[rail_type]
    )

    if result.status == RailStatus.BLOCKED:
        raise GuardrailBlockedError(
            f"Content blocked by NeMo rail: {result.rail}"
        )

    if result.status not in (
        RailStatus.PASSED,
        RailStatus.MODIFIED
    ):
        raise RuntimeError("Unexpected NeMo rail status")

    if not isinstance(result.content, str):
        raise RuntimeError("NeMo returned invalid content")

    return result.content


async def run_input_rails(text: str) -> str:
    """
    Run input rails and return the PII-masked user request.
    """

    return await _run_rails(text, RailType.INPUT)


async def run_output_rails(text: str) -> str:
    """
    Run output rails and return the PII-masked AI response.
    """

    return await _run_rails(text, RailType.OUTPUT)
