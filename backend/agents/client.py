import logging
import re
import time

from groq import APIError, Groq, RateLimitError
from langchain_groq import ChatGroq

from backend.core.config import settings


logger = logging.getLogger(__name__)
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}


def _unique_models(models: list[str]) -> list[str]:
    seen = []
    for model in models:
        if model and model not in seen:
            seen.append(model)
    return seen


def _parse_wait_seconds(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    if response is not None:
        header = response.headers.get("retry-after")
        if header:
            try:
                return float(header)
            except ValueError:
                pass
    text = str(exc)
    match = re.search(
        r"try again in (?:(\d+)m(?!s))?(?:([\d.]+)(ms|s))?",
        text,
        re.IGNORECASE
    )
    if match and (match.group(1) or match.group(2)):
        minutes = float(match.group(1) or 0)
        amount = float(match.group(2) or 0)
        unit = (match.group(3) or "s").lower()
        seconds = amount / 1000.0 if unit == "ms" else amount
        return minutes * 60 + seconds
    return None


def _record_cooldown(model: str, exc: Exception) -> None:
    if not isinstance(exc, RateLimitError):
        return
    wait = _parse_wait_seconds(exc)
    if wait is None:
        wait = 15.0
    _MODEL_COOLDOWN_UNTIL[model] = max(
        _MODEL_COOLDOWN_UNTIL.get(model, 0.0),
        time.monotonic() + wait + 0.5
    )


def _available_models(models: list[str]) -> tuple[list[str], float | None]:
    now = time.monotonic()
    ready = []
    shortest_wait = None
    for model in models:
        until = _MODEL_COOLDOWN_UNTIL.get(model, 0.0)
        if until <= now:
            ready.append(model)
        else:
            remaining = until - now
            if shortest_wait is None or remaining < shortest_wait:
                shortest_wait = remaining
    return ready, shortest_wait


def call_with_model_fallback(
    models: list[str],
    invoke_fn,
    retry_exceptions: tuple,
    label: str = "Groq",
    max_wait_seconds: float = 45.0,
    max_rounds: int = 3,
):
    last_error = None
    failure_counts: dict[str, int] = {}
    for attempt in range(max_rounds):
        eligible = [m for m in models if failure_counts.get(m, 0) < 2]
        if not eligible:
            break
        ready, shortest_wait = _available_models(eligible)
        if not ready:
            if (
                attempt + 1 < max_rounds
                and shortest_wait is not None
                and shortest_wait <= max_wait_seconds
            ):
                logger.warning(
                    "All %s models rate-limited; waiting %.1fs for reset",
                    label,
                    shortest_wait
                )
                time.sleep(shortest_wait)
                ready, _ = _available_models(eligible)
            if not ready:
                if last_error is not None:
                    break
                ready = list(eligible)
        for index, model in enumerate(ready):
            try:
                return invoke_fn(model, index)
            except retry_exceptions as exc:
                last_error = exc
                if isinstance(exc, RateLimitError):
                    _record_cooldown(model, exc)
                else:
                    failure_counts[model] = failure_counts.get(model, 0) + (
                        1 if "json_validate_failed" in str(exc) else 2
                    )
                logger.warning(
                    "%s model %s failed (%s); trying next free fallback",
                    label,
                    model,
                    type(exc).__name__
                )
        if attempt + 1 < max_rounds:
            remaining_models = [
                m for m in models if failure_counts.get(m, 0) < 2
            ]
            if not remaining_models:
                break
            _, shortest_wait = _available_models(remaining_models)
            if (
                shortest_wait is not None
                and 0 < shortest_wait <= max_wait_seconds
            ):
                logger.warning(
                    "All %s models failed; waiting %.1fs before retry",
                    label,
                    shortest_wait
                )
                time.sleep(shortest_wait)
            elif any(
                _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= time.monotonic()
                for m in remaining_models
            ):
                continue
            else:
                break
    raise last_error


SEARCH_MODELS = _unique_models([
    settings.GROQ_MODEL,
    settings.GROQ_FAST_MODEL,
])

AGENT_MODELS = _unique_models([
    settings.GROQ_PLANNER_MODEL,
    settings.GROQ_FAST_MODEL,
    settings.GROQ_MODEL,
])

PLANNER_MODELS = _unique_models([
    settings.GROQ_PLANNER_MODEL,
    settings.GROQ_MODEL,
    settings.GROQ_FAST_MODEL,
])

VERIFIER_MODELS = _unique_models([
    settings.GROQ_FAST_MODEL,
    settings.GROQ_PLANNER_MODEL,
    settings.GROQ_MODEL,
    settings.GROQ_SAFEGUARD_MODEL,
])

SAFEGUARD_MODELS = _unique_models([
    settings.GROQ_SAFEGUARD_MODEL,
    settings.GROQ_FAST_MODEL,
    settings.GROQ_PLANNER_MODEL,
])


def build_chat_model(
    model: str,
    temperature: float = 0.2,
    max_tokens: int = 768,
    timeout: int = 30,
    max_retries: int = 0,
    reasoning_effort: str | None = "low",
) -> ChatGroq:
    kwargs = {
        "model": model,
        "api_key": settings.GROQ_API_KEY,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "max_retries": max_retries,
        "timeout": timeout,
    }
    if reasoning_effort and "gpt-oss" in model:
        kwargs["reasoning_effort"] = reasoning_effort
    return ChatGroq(**kwargs)


llm = build_chat_model(
    model=settings.GROQ_FAST_MODEL,
    temperature=0.2,
    max_tokens=768,
    timeout=30,
    max_retries=1,
    reasoning_effort="low",
)

groq_client = Groq(api_key=settings.GROQ_API_KEY, timeout=30.0, max_retries=0)


def groq_chat_with_fallback(models: list[str], **kwargs):
    def _invoke(model: str, index: int):
        call_kwargs = dict(kwargs)
        if "gpt-oss" not in model:
            call_kwargs.pop("reasoning_effort", None)
        if index > 0 and call_kwargs.get("tool_choice") == "required":
            call_kwargs["tool_choice"] = "auto"
        return groq_client.chat.completions.create(
            model=model,
            **call_kwargs
        )

    return call_with_model_fallback(
        models=models,
        invoke_fn=_invoke,
        retry_exceptions=(APIError,),
        label="Groq",
    )
