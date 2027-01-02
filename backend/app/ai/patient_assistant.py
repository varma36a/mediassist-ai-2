"""Answers a question about one patient. It receives a record; it never fetches one."""

import re
from dataclasses import dataclass

from openai import AsyncOpenAI

from app.ai.client import complete
from app.ai.context.builder import PatientContextBuilder
from app.ai.context.manager import ContextManager
from app.ai.context.models import AssembledContext
from app.ai.context.prompts import PromptManager
from app.ai.memory.models import Turn
from app.clinic.models import Patient

_CITATION = re.compile(r"\[([A-Z]+-[A-Z0-9]+|PROFILE)\]")


@dataclass(frozen=True)
class PatientAnswer:
    text: str
    context: AssembledContext
    cited: list[str]
    warnings: list[str]
    actual_prompt_tokens: int | None


def check_citations(answer: str, context: AssembledContext) -> tuple[list[str], list[str]]:
    """Code, not the model, decides whether a cited source really exists."""
    known = {item.source_id for item in context.included}
    cited = list(dict.fromkeys(_CITATION.findall(answer)))
    valid = [source for source in cited if source in known]
    warnings = []
    if len(valid) != len(cited):
        warnings.append("The answer cites a source that was not provided. Check it carefully.")
    if not valid:
        warnings.append("The answer cites no valid source. Check it against the record.")
    return valid, warnings


class PatientAssistant:
    def __init__(
        self, builder: PatientContextBuilder, manager: ContextManager, prompts: PromptManager
    ) -> None:
        self._builder = builder
        self._manager = manager
        self._prompts = prompts

    def build_context(self, patient: Patient, question: str, turns: list[Turn]) -> AssembledContext:
        return self._manager.assemble(
            patient.id, self._builder.build(patient), question, [t.question for t in turns]
        )

    def conversation_text(self, turns: list[Turn]) -> str:
        return self._prompts.conversation_text(turns)

    async def answer(
        self,
        client: AsyncOpenAI,
        model: str,
        patient: Patient,
        question: str,
        turns: list[Turn],
    ) -> PatientAnswer:
        context = self.build_context(patient, question, turns)
        messages = self._prompts.patient_question(context, question, turns)
        result = await complete(client, model, messages)
        cited, warnings = check_citations(result.text, context)
        return PatientAnswer(result.text, context, cited, warnings, result.prompt_tokens)
