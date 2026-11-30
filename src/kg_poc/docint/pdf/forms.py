"""Fillable form fields (AcroForm): the field name and the value that was typed or ticked."""

from __future__ import annotations

from typing import Any

from kg_poc.docint.model import Block, BlockKind
from kg_poc.docint.pdf.view import PageView


def _field(annot: Any) -> tuple[str, str] | None:
    """Return the name and value of a form field, or None."""
    obj = annot.get_object()
    if obj.get("/Subtype") != "/Widget":
        return None
    parent = obj.get("/Parent")
    holder = parent.get_object() if parent is not None else obj
    name = obj.get("/T") or holder.get("/T")
    value = obj.get("/V") if obj.get("/V") is not None else holder.get("/V")
    if name is None:
        return None
    text = "" if value is None else str(value)
    if text in {"/Yes", "/On"}:
        text = "checked"
    elif text in {"/Off"}:
        text = "unchecked"
    return str(name), text


class FormExtractor:
    """Extracts form fields from a PDF page."""

    name = "form"

    def extract(self, view: PageView) -> list[Block]:
        """Extract this kind of block from one page view."""
        annots = view.page.get("/Annots")
        rows = tuple(f for a in (annots.get_object() if annots is not None else []) if (f := _field(a)))
        if not rows:
            return []
        return [Block(BlockKind.FORM_FIELD, "", page=view.number, rows=rows, parser="pdf-form")]
