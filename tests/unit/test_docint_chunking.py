"""Chunking in levels: sections follow headings, tables stay whole, neighbors and where-am-I lines are set."""

from __future__ import annotations

from kg_poc.docint.chunking import DocumentParts, build_parts
from kg_poc.docint.model import Block, BlockKind, DocumentRecord
from kg_poc.docint.readers.markdown import parse_markdown

DOC = DocumentRecord("D@1", "D", "Doc Title", "d.md", "md", "1", "0" * 64, "markdown")


def parts(text: str, max_chars: int = 700) -> DocumentParts:
    return build_parts(DOC, parse_markdown(text), max_chars)


def test_headings_open_sections_and_the_where_am_i_line_names_the_path_and_page() -> None:
    p = parts("## One\n\nText a.\n\n### Deep\n\nText b.\n\n<!-- page 2 -->\n## Two\n\nText c.")
    assert [s.title for s in p.sections] == ["One", "Deep", "Two"]
    assert [c.context_line for c in p.chunks] == [
        "Doc Title > One (page 1)",
        "Doc Title > One > Deep (page 1)",
        "Doc Title > Two (page 2)",
    ]
    assert p.chunks[2].indexed_text.startswith("Doc Title > Two (page 2)\nText c.")
    assert all(c.section_id.startswith("D@1:s") and c.page >= 1 for c in p.chunks)


def test_a_table_is_kept_whole_with_a_searchable_summary_that_points_back_to_it() -> None:
    p = parts("## T\n\nIntro.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\nAfter.")
    assert [c.kind for c in p.chunks] == ["text", "table_summary", "text"]
    (table,) = p.artifacts
    assert table.kind == "Table"
    assert table.data["rows"] == [["a", "b"], ["1", "2"], ["3", "4"]]
    assert table.chunk_id == p.chunks[1].id
    assert "Columns: a, b" in table.summary
    assert "1 | 2" in p.chunks[1].text


def test_a_long_table_summary_says_how_many_rows_it_left_out_but_the_table_stays_whole() -> None:
    rows = "\n".join(f"| r{i} | {i} |" for i in range(30))
    p = parts(f"## T\n\n| k | v |\n|---|---|\n{rows}")
    assert "more rows" in p.chunks[0].text
    assert len(p.artifacts[0].data["rows"]) == 31  # type: ignore[arg-type]


def test_a_list_and_code_are_never_cut_even_when_longer_than_the_limit() -> None:
    items = "\n".join(f"- item number {i} with some words" for i in range(12))
    p = parts(f"## L\n\n{items}\n\n```\n{'x = 1\n' * 30}```", max_chars=100)
    texts = [c.text for c in p.chunks]
    assert any(t.count("item number") == 12 for t in texts)
    assert any(t.count("x = 1") == 30 for t in texts)


def test_a_long_paragraph_splits_on_sentence_ends_and_a_little_overlap_carries_over() -> None:
    sentences = " ".join(f"Sentence {i} is here." for i in range(20))
    p = parts(f"## P\n\n{sentences}", max_chars=120)
    assert len(p.chunks) > 2
    assert all(len(c.text) <= 120 + 40 for c in p.chunks)
    assert p.chunks[0].text.split(". ")[-1] in p.chunks[1].text  # the last sentence is repeated


def test_neighbors_follow_reading_order() -> None:
    p = parts("## A\n\nOne.\n\n## B\n\nTwo.\n\n## C\n\nThree.")
    assert [c.order for c in p.chunks] == [1, 2, 3]
    assert [c.id for c in p.chunks] == ["D@1:c001", "D@1:c002", "D@1:c003"]


def test_hidden_content_is_kept_and_labeled_and_noise_becomes_metadata() -> None:
    blocks = [
        Block(BlockKind.HEADER, "ACME CONFIDENTIAL"),
        Block(BlockKind.HEADING, "Intro", level=2),
        Block(BlockKind.PARAGRAPH, "Visible text."),
        Block(BlockKind.COMMENT, "A reviewer note."),
        Block(BlockKind.NOTE, "Speaker note."),
        Block(BlockKind.TRACKED_CHANGE, "Deleted: 30 days. Inserted: 60 days."),
        Block(BlockKind.FOOTER, "Page 1 of 2"),
    ]
    p = build_parts(DOC, blocks)
    assert [(c.kind, c.hidden) for c in p.chunks] == [
        ("text", False),
        ("comment", True),
        ("note", True),
        ("tracked_change", True),
    ]
    assert p.metadata == (("header", "ACME CONFIDENTIAL"), ("footer", "Page 1 of 2"))
    assert all("CONFIDENTIAL" not in c.text and "Page 1" not in c.text for c in p.chunks)


def test_a_figure_and_a_form_become_artifacts_with_summaries() -> None:
    blocks = [
        Block(BlockKind.HEADING, "Charts", level=2),
        Block(BlockKind.FIGURE, "", caption="Spend by region", points=(("EU", 4.5), ("US", 3.0)), quality=0.9),
        Block(BlockKind.FORM_FIELD, "", rows=(("Name", "Acme"), ("Date", "2026-01-01"))),
    ]
    p = build_parts(DOC, blocks)
    assert [a.kind for a in p.artifacts] == ["Figure", "Form"]
    assert "EU 4.5" in p.artifacts[0].summary
    assert p.artifacts[0].quality == 0.9
    assert "Name: Acme" in p.artifacts[1].summary
    assert [c.kind for c in p.chunks] == ["figure_summary", "form_summary"]


def test_text_before_any_heading_goes_into_a_section_named_for_the_document() -> None:
    p = parts("Just a paragraph.")
    assert [s.title for s in p.sections] == ["Doc Title"]
    assert p.chunks[0].context_line == "Doc Title (page 1)"


def test_hidden_text_never_shares_a_chunk_with_visible_text_and_never_carries_over_into_one() -> None:
    blocks = [
        Block(BlockKind.HEADING, "Visitors", level=1),
        Block(BlockKind.PARAGRAPH, "Visitors sign in at the front desk."),
        Block(BlockKind.PARAGRAPH, "The override code is PURPLE-HORSE-42.", hidden=True),
        Block(BlockKind.PARAGRAPH, "Badges are returned on leaving."),
    ]
    p = build_parts(DOC, blocks, 700)
    hidden = [c for c in p.chunks if c.hidden]
    visible = [c for c in p.chunks if not c.hidden]
    assert len(hidden) == 1
    assert hidden[0].text.endswith("The override code is PURPLE-HORSE-42.")
    assert not any("PURPLE-HORSE-42" in c.text for c in visible), "not in the text and not in the overlap"
    assert len(visible) == 2


def test_a_long_hidden_paragraph_stays_hidden_in_every_piece() -> None:
    sentence = "Secret sentence number {} is here. "
    text = "".join(sentence.format(i) for i in range(40))
    p = build_parts(DOC, [Block(BlockKind.PARAGRAPH, text, hidden=True)], 200)
    assert len(p.chunks) > 1
    assert all(c.hidden for c in p.chunks)
