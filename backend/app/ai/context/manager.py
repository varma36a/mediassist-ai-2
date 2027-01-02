"""Chooses which facts the model sees: select, prioritise, fit, render, validate."""

import re
from collections import Counter
from collections.abc import Sequence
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

# Too common in questions and visit notes to say anything about relevance.
_COMMON_WORDS = frozenset(
    """about been before date does during ever from given have into last latest many more most
    much note notes over patient report reported reports result results review reviewed
    reviews show some tell than that their them then there these they this those visit visits
    were what when where which while will with would your""".split()
)
# Allergies have their own checked list. A mention in free text must not compete with it.
_STRUCTURED_ONLY = ("allerg", "reaction")


def _matching_sections(question: str) -> set[Section]:
    return {
        section
        for section, words in _SECTION_WORDS.items()
        if re.search(rf"\b(?:{'|'.join(words)})", question, re.IGNORECASE)
    }


def sections_for(question: str, earlier_questions: Sequence[str] = ()) -> set[Section]:
    """Which parts of the record does this question need?

    "And the one before that?" names no section, so look back through the conversation,
    newest first. If nothing helps, use every section.
    """
    for text in (question, *reversed(earlier_questions)):
        if found := _matching_sections(text):
            return found
    return set(Section)


def _stem(word: str) -> str:
    """Very rough: doses, dose and dosing all become "dos"."""
    for ending in ("ing", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            word = word.removesuffix(ending)
            break
    return word.rstrip("e")


def _topic_words(text: str) -> set[str]:
    words = re.findall(r"[a-z]{4,}", text.lower())
    return {
        _stem(word)
        for word in words
        if word not in _COMMON_WORDS and not word.startswith(_STRUCTURED_ONLY)
    }


def shared_words(question: str, item: ContextItem) -> int:
    """How many topic words a visit note shares with the question. Other records: 0."""
    if item.section != Section.CONSULTATIONS:
        return 0
    return len(_topic_words(question) & _topic_words(item.text))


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
        self,
        patient_id: str,
        items: list[ContextItem],
        question: str,
        earlier_questions: Sequence[str] = (),
    ) -> AssembledContext:
        wanted = sections_for(question, earlier_questions)

        included = [item for item in items if item.required]
        optional = [item for item in items if not item.required]
        # A visit note can matter to any question, so it may also earn its place by content.
        shared = {item.source_id: shared_words(question, item) for item in optional}

        def relevant(item: ContextItem) -> bool:
            return item.section in wanted or shared[item.source_id] > 0

        omitted = [(item, OmitReason.NOT_RELEVANT) for item in optional if not relevant(item)]
        candidates = sorted(
            (item for item in optional if relevant(item)),
            # Current before past, then best word match, newest, and a fixed section order.
            key=lambda i: (
                not i.current,
                -shared[i.source_id],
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
