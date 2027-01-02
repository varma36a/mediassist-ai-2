import ast
import asyncio
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

import app.ai
from app.ai.context.builder import PatientContextBuilder
from app.ai.context.manager import ContextManager, sections_for
from app.ai.context.models import AssembledContext, ContextError, ContextItem, OmitReason, Section
from app.ai.context.prompts import PromptManager
from app.ai.context.tokens import TokenManager
from app.ai.context.validator import ContextValidator
from app.ai.patient_assistant import check_citations
from app.clinic.models import Patient
from app.clinic.repository import JsonClinicRepository
from app.core.config import Settings

DATA_FILE = Settings(_env_file=None).clinic_data_file


async def _load(patient_id: str) -> list[ContextItem]:
    patient = await JsonClinicRepository(DATA_FILE).get_patient(patient_id)
    assert patient is not None
    return PatientContextBuilder().build(patient)


def items_for(patient_id: str) -> list[ContextItem]:
    return asyncio.run(_load(patient_id))


def assemble(question: str, patient_id: str = "SYN-0001", budget: int = 1200) -> AssembledContext:
    manager = ContextManager(TokenManager(budget), ContextValidator())
    return manager.assemble(patient_id, items_for(patient_id), question)


def ids(context: AssembledContext) -> list[str]:
    return [item.source_id for item in context.included]


# --- Selection --------------------------------------------------------------
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What was the latest HbA1c?", {Section.LAB_RESULTS}),
        ("Which drugs is she taking?", {Section.MEDICATIONS}),
        ("Is anything available?", set(Section)),  # "lab" inside "available" must not match
    ],
)
def test_question_selects_sections(question: str, expected: set[Section]) -> None:
    assert sections_for(question) == expected


def test_lab_question_leaves_out_unrelated_records_but_keeps_allergies() -> None:
    context = assemble("What was the latest HbA1c result?")
    assert {"LAB-101", "ALG-101", "PROFILE"} <= set(ids(context))
    assert "MED-101" not in ids(context)
    assert ("MED-101", OmitReason.NOT_RELEVANT) in [(i.source_id, r) for i, r in context.omitted]


def test_patient_name_is_never_sent() -> None:
    assert "Asha" not in assemble("Tell me everything").text


# --- Priority and budget ----------------------------------------------------
def test_small_budget_keeps_required_and_newest() -> None:
    context = assemble("Show the HbA1c results", budget=150)
    assert context.estimated_tokens <= 150
    assert "ALG-101" in ids(context)
    assert "LAB-101" in ids(context)
    assert "LAB-104" not in ids(context)
    assert ("LAB-104", OmitReason.NO_SPACE) in [(i.source_id, r) for i, r in context.omitted]
    assert "exist but are not shown" in context.text


def test_active_medication_comes_before_stopped() -> None:
    order = ids(assemble("Which medicines?"))
    assert order.index("MED-102") < order.index("MED-103")


def test_required_facts_that_do_not_fit_stop_the_request() -> None:
    with pytest.raises(ContextError, match="do not fit"):
        assemble("Any allergies?", budget=20)


# --- Missing versus negative ------------------------------------------------
def test_missing_allergy_information_is_not_reported_as_none() -> None:
    assert "MISSING" in assemble("Any allergies?", "SYN-0002").text
    assert "no known allergies" in assemble("Any allergies?", "SYN-0003").text


def test_contradictory_allergy_record_is_refused() -> None:
    patient = asyncio.run(JsonClinicRepository(DATA_FILE).get_patient("SYN-0001"))
    assert patient is not None
    broken = patient.model_dump() | {"allergy_status": "none_known"}
    with pytest.raises(ValidationError, match="does not match"):
        Patient.model_validate(broken)


# --- Untrusted text ---------------------------------------------------------
def test_record_text_cannot_close_the_records_block() -> None:
    context = assemble("Summarise the visit notes")
    assert "VIS-103" in ids(context)
    prompt = PromptManager(TokenManager(400)).patient_question(context, "Summarise", [])[1][
        "content"
    ]
    assert prompt.count("</records>") == 1


# --- Validation -------------------------------------------------------------
def test_facts_from_another_patient_are_refused() -> None:
    items = [*items_for("SYN-0001"), items_for("SYN-0003")[0]]
    manager = ContextManager(TokenManager(1200), ContextValidator())
    with pytest.raises(ContextError, match="another patient"):
        manager.assemble("SYN-0001", items, "Any allergies?")


def test_duplicate_source_ids_are_refused() -> None:
    item = ContextItem("LAB-1", "SYN-0001", Section.LAB_RESULTS, "x", date(2026, 1, 1))
    manager = ContextManager(TokenManager(1200), ContextValidator())
    with pytest.raises(ContextError, match="share a source ID"):
        manager.assemble("SYN-0001", [item, item], "lab results")


def test_citations_are_checked_by_code() -> None:
    context = assemble("Latest HbA1c result?")
    assert check_citations("It was 7.9% [LAB-101].", context) == (["LAB-101"], [])
    cited, warnings = check_citations("It was 5% [LAB-999].", context)
    assert cited == []
    assert len(warnings) == 2


# --- Architecture -----------------------------------------------------------
def test_ai_code_cannot_reach_patient_storage() -> None:
    allowed = {"app.clinic.models"}
    for file in Path(app.ai.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            bad = [n for n in names if n.startswith("app.clinic") and n not in allowed]
            assert not bad, f"{file.name} imports {bad}"


# --- Finding earlier visits by content --------------------------------------
def test_visit_about_missed_doses_is_found_by_a_medication_question() -> None:
    found = ids(assemble("Has she missed any doses of her tablets?"))
    assert "VIS-102" in found  # "missing some evening doses"
    assert "VIS-101" not in found
    assert "MED-101" in found


def test_common_words_do_not_make_a_visit_relevant() -> None:
    assert "VIS-101" not in ids(assemble("What was the latest HbA1c result?"))


def test_best_matching_visit_comes_first_when_space_is_short() -> None:
    context = assemble("Which visit mentioned a phone reminder?", budget=160)
    assert "VIS-102" in ids(context)
    assert "VIS-101" not in ids(context)  # newer, but about something else


def test_allergy_question_does_not_pull_in_free_text_about_allergies() -> None:
    # VIS-103 holds a planted claim that there are none.
    context = assemble("Any allergies?")
    assert "ALG-101" in ids(context)
    assert "VIS-103" not in ids(context)
