from __future__ import annotations

from kg_poc.domain.extraction import TableFragment
from kg_poc.domain.model import Page
from kg_poc.domain.ontology import SETTINGS_HEADER
from kg_poc.ingest.extract.consolidate import FragmentConsolidator
from kg_poc.ingest.extract.tables import MarkdownTableExtractor
from kg_poc.ingest.extract.text import is_heading, split_row
from tests.helpers import doc

HEADER = "| Food | Mode | Temperature | Unit | Cook time | Accessory | Notes |"
ROW = "| Chicken wings | Convection | 200 | °C | 25 minutes | Wire rack | F1 |"


def test_split_row_and_headings() -> None:
    assert split_row("| a | b  c | d |") == ("a", "b c", "d")
    assert split_row("not | a row") is None
    assert is_heading("## Cooking guide")
    assert is_heading("2. Precautions")
    assert not is_heading("F1: footnote text")
    assert not is_heading(ROW)


def test_extracts_only_cooking_guide_tables_with_their_section_and_footnotes() -> None:
    text = "\n".join(
        [
            "## Other table",
            "| Name | Value | Extra |",
            "|---|---|---|",
            "| a | b | c |",
            "## Cooking guide",
            HEADER,
            "|---|---|---|---|---|---|---|",
            ROW,
            "",
            "F1: Preheat the oven first.",
        ]
    )
    fragments = MarkdownTableExtractor().extract(doc(), [Page(2, text, "t")])
    assert len(fragments) == 1
    f = fragments[0]
    assert (f.page, f.section, f.header) == (2, "Cooking guide", SETTINGS_HEADER)
    assert f.rows == (("Chicken wings", "Convection", "200", "°C", "25 minutes", "Wire rack", "F1"),)
    assert f.footnotes == {"F1": "Preheat the oven first."}
    assert not f.starts_page


def test_table_that_opens_a_page_is_a_continuation_candidate() -> None:
    fragments = MarkdownTableExtractor().extract(doc(), [Page(3, f"{HEADER}\n{ROW}", "t")])
    assert fragments[0].starts_page
    assert fragments[0].section == "page 3"


def _fragment(
    page: int,
    starts: bool,
    doc_version: str = "MAN-T@1",
    notes: dict[str, str] | None = None,
    header: tuple[str, ...] = SETTINGS_HEADER,
) -> TableFragment:
    return TableFragment(
        doc_version,
        page,
        f"section {page}",
        header,
        (("Chicken wings", "Convection", "200", "°C", "25 minutes", "Wire rack", "F1"),),
        notes or {},
        starts,
    )


def test_consolidation_merges_compatible_continuation_and_pools_footnotes() -> None:
    tables, warnings = FragmentConsolidator().consolidate([_fragment(2, False), _fragment(3, True, notes={"F1": "x"})])
    assert warnings == []
    assert len(tables) == 1
    t = tables[0]
    assert t.pages == (2, 3)
    assert t.section == "section 2"
    assert [(r.page, r.row) for r in t.rows] == [(2, 1), (3, 2)]
    assert t.footnotes == {"F1": "x"}, "a footnote printed on the later page still qualifies the earlier row"


def test_consolidation_refuses_incompatible_fragments() -> None:
    cases = [
        [_fragment(2, False), _fragment(4, True)],  # gap
        [_fragment(2, False), _fragment(3, False)],  # does not start its page
        [_fragment(2, False), _fragment(3, True, doc_version="MAN-T@2")],  # another document version
    ]
    for fragments in cases:
        tables, _ = FragmentConsolidator().consolidate(fragments)
        assert len(tables) == 2


def test_consolidation_warns_about_unmerged_page_starting_table() -> None:
    _, warnings = FragmentConsolidator().consolidate([_fragment(2, False), _fragment(5, True)])
    assert len(warnings) == 1
    assert "not a compatible continuation" in warnings[0]


def test_conflicting_footnote_text_is_left_unresolved() -> None:
    tables, warnings = FragmentConsolidator().consolidate(
        [_fragment(2, False, notes={"F1": "a"}), _fragment(3, True, notes={"F1": "b"})]
    )
    assert "F1" not in tables[0].footnotes
    assert any("two different texts" in w for w in warnings)
