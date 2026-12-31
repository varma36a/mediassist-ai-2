"""Chooses which facts the model sees: select, prioritise, fit, render, validate."""

import re
from collections import Counter
from datetime import date

from app.ai.context.models import (
    AssembledContext,
    ContextItem,
    OmitReason,
    Section,
)
from app.ai.context.tokens import TokenManager
from app.ai.context.validator import ContextValidator

# Matched at the start of a word, so "lab" matches "labs" but not "available".
_SECTION_WORDS: dict[Section, tuple[str, ...]] = {
    Section.MEDICATIONS: ("medic", "drug", "tablet", "dose", "taking", "takes", "prescri"),
    Section.LAB_RESULTS: ("lab", "test", "result", "hba1c", "blood", "creatinine", "sugar"),
    Section.CONDITIONS: ("condition", "histor", "diagnos", "disease", "diabet", "hypertens"),
    Section.CONSULTATIONS: ("visit", "consult", "note", "seen", "follow", "histor"),
    Section.ALLERGIES: ("allerg", "reaction"),
}
_ORDER = list(Section)


def sections_for(question: str) -> set[Section]:
    """Which parts of the record does this question need? If unsure, all of them."""
    found = {
        section
        for section, words in _SECTION_WORDS.items()
        if re.search(rf"\b(?:{'|'.join(words)})", question, re.IGNORECASE)
    }
    return found or set(Section)


def clean(text: str) -> str:
    """Record text is untrusted. Keep it on one line and unable to close our tags."""
    return " ".join(text.replace("<", "‹").replace(">", "›").split())


def render(included: list[ContextItem], omitted: list[tuple[ContextItem, OmitReason]]) -> str:
    lines = []
    for section in _ORDER:
        in_section = [item for item in included if item.section == section]
        if not in_section:
            continue
        lines.append(f"## {section}")
        for item in in_section:
            when = f" ({item.recorded_on.isoformat()})" if item.recorded_on else ""
            lines.append(f"[{item.source_id}]{when} {clean(item.text)}")
    left_out = Counter(item.section for item, _ in omitted)
    if left_out:
        summary = ", ".join(f"{left_out[s]} in {s}" for s in _ORDER if left_out[s])
        lines.append(f"## not shown\nRecords that exist but are not shown here: {summary}")
    return "\n".join(lines)


class ContextManager:
    def __init__(self, tokens: TokenManager, validator: ContextValidator) -> None:
        self._tokens = tokens
        self._validator = validator

    def assemble(
        self, patient_id: str, items: list[ContextItem], question: str
    ) -> AssembledContext:
        wanted = sections_for(question)

        included = [item for item in items if item.required]
        optional = [item for item in items if not item.required]
        omitted = [
            (item, OmitReason.NOT_RELEVANT) for item in optional if item.section not in wanted
        ]
        candidates = sorted(
            (item for item in optional if item.section in wanted),
            # Current before past, then newest first, then a fixed section order.
            key=lambda i: (
                not i.current,
                -(i.recorded_on or date.min).toordinal(),
                _ORDER.index(i.section),
            ),
        )

        # Treat every candidate as left out, then bring in each one that still fits.
        # Measuring the full rendered text means headings and notes are counted too.
        waiting = [(item, OmitReason.NO_SPACE) for item in candidates]
        for entry in list(waiting):
            others = [other for other in waiting if other is not entry]
            if self._tokens.fits(render([*included, entry[0]], omitted + others)):
                included.append(entry[0])
                waiting = others

        omitted += waiting
        text = render(included, omitted)
        context = AssembledContext(
            patient_id=patient_id,
            included=included,
            omitted=omitted,
            text=text,
            estimated_tokens=self._tokens.estimate(text),
        )
        self._validator.validate(context, items, self._tokens)
        return context
