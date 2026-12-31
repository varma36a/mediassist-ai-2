"""The one place that knows how to talk to a model server."""

from dataclasses import dataclass
from typing import Literal, TypedDict

from openai import APIConnectionError, APIError, APITimeoutError, AsyncOpenAI, NotFoundError

from app.core.config import Settings

SYSTEM_PROMPT = (
    "You explain general medical terms in plain language for a software demo. "
    "Do not diagnose, prescribe or advise on treatment. "
    "If you are not sure, say so. Answer in at most three sentences."
)


class Message(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int | None  # the real count, when the server reports it


class LLMError(Exception):
    """The model could not answer. The message is safe to show to a developer."""


def create_client(settings: Settings) -> AsyncOpenAI:
    if not settings.llm_base_url:
        raise LLMError("MEDIASSIST_LLM_BASE_URL is not set. Copy .env.example to .env.")
    return AsyncOpenAI(
        base_url=settings.llm_base_url,
        api_key="ollama",  # required by the library, ignored by a local Ollama
        timeout=settings.llm_timeout_seconds,
        max_retries=0,  # retries belong to the harness, in Phase 8
    )


async def complete(client: AsyncOpenAI, model: str, messages: list[Message]) -> Completion:
    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0,
            reasoning_effort="none",  # skip "thinking" so a small model answers sooner
        )
    except APITimeoutError as error:  # a subclass of APIConnectionError, so it goes first
        raise LLMError("The model took too long to answer.") from error
    except APIConnectionError as error:
        raise LLMError("Cannot reach the model server. Is Ollama running?") from error
    except NotFoundError as error:
        raise LLMError(f"Model not found. Try: ollama pull {model}") from error
    except APIError as error:  # anything else the server reports; keep this one last
        raise LLMError("The model server returned an error.") from error

    answer = completion.choices[0].message.content
    if not answer or not answer.strip():
        raise LLMError("The model returned an empty answer.")
    usage = completion.usage
    return Completion(answer.strip(), usage.prompt_tokens if usage else None)


async def ask(client: AsyncOpenAI, model: str, question: str) -> str:
    """A general question, with no patient data."""
    messages: list[Message] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    return (await complete(client, model, messages)).text
