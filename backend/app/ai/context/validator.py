"""The last check before context leaves for the model."""

from app.ai.context.models import AssembledContext, ContextError, ContextItem
from app.ai.context.tokens import TokenManager


class ContextValidator:
    def validate(
        self, context: AssembledContext, all_items: list[ContextItem], tokens: TokenManager
    ) -> None:
        if any(item.patient_id != context.patient_id for item in all_items):
            raise ContextError("Facts from another patient were found.")

        ids = [item.source_id for item in context.included]
        if len(ids) != len(set(ids)):
            raise ContextError("Two facts share a source ID, so citations would be unclear.")

        missing = {i.source_id for i in all_items if i.required} - set(ids)
        if missing:
            raise ContextError("A required fact was left out.")

        if not tokens.fits(context.text):
            raise ContextError("The required facts do not fit in the token budget.")
