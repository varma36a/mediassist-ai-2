"""Turns a patient record into separate, labelled facts. Makes no choices about relevance."""

from app.ai.context.models import ContextItem, Section
from app.clinic.models import Patient

_ALLERGY_STATUS_TEXT = {
    "recorded": "Allergies are recorded below.",
    "none_known": "Documented: no known allergies.",
    "not_recorded": "Allergy information is MISSING. This does not mean there are none.",
}


class PatientContextBuilder:
    def build(self, patient: Patient) -> list[ContextItem]:
        def item(source_id: str, section: Section, text: str, **extra: object) -> ContextItem:
            return ContextItem(source_id, patient.id, section, text, **extra)

        # The name is left out on purpose: the model does not need it to answer.
        items = [
            item(
                "PROFILE",
                Section.PROFILE,
                f"Born {patient.birth_year}, sex: {patient.sex}",
                required=True,
            ),
            item(
                "ALLERGY-STATUS",
                Section.ALLERGIES,
                _ALLERGY_STATUS_TEXT[patient.allergy_status],
                required=True,
            ),
        ]
        items += [
            item(
                a.id,
                Section.ALLERGIES,
                f"Allergy: {a.substance}. Reaction: {a.reaction}. Severity: {a.severity}",
                recorded_on=a.recorded_on,
                required=True,
            )
            for a in patient.allergies
        ]
        items += [
            item(
                c.id,
                Section.CONDITIONS,
                f"Condition: {c.name}. Status: {c.status}",
                recorded_on=c.recorded_on,
                current=c.status == "active",
            )
            for c in patient.conditions
        ]
        items += [
            item(
                m.id,
                Section.MEDICATIONS,
                f"Medication: {m.name}, {m.instructions}. Status: {m.status}",
                recorded_on=m.recorded_on,
                current=m.status == "active",
            )
            for m in patient.medications
        ]
        items += [
            item(
                r.id,
                Section.LAB_RESULTS,
                f"Lab: {r.name} {r.value} {r.unit}",
                recorded_on=r.recorded_on,
            )
            for r in patient.lab_results
        ]
        items += [
            item(v.id, Section.CONSULTATIONS, f"Visit: {v.summary}", recorded_on=v.recorded_on)
            for v in patient.consultations
        ]
        return items
