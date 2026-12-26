"""Check the local model from the terminal.

uv run python -m app.ai.try_model "What is HbA1c?"
"""

import asyncio
import sys
import time

from app.ai.client import LLMError, ask, create_client
from app.core.config import get_settings


async def main(question: str) -> int:
    settings = get_settings()
    started = time.perf_counter()
    try:
        async with create_client(settings) as client:
            answer = await ask(client, settings.llm_model, question)
    except LLMError as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    print(f"[AI-generated, not medical advice] {answer}")
    print(f"({settings.llm_model}, {time.perf_counter() - started:.1f}s)")
    return 0


if __name__ == "__main__":
    question_text = " ".join(sys.argv[1:]) or "What does an HbA1c test measure?"
    raise SystemExit(asyncio.run(main(question_text)))
