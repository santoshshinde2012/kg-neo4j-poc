"""docs/one-pdf-journey.md shows what the last real run of scripts/capture_one_pdf.sh saved, and says what is true."""

from __future__ import annotations

import json
import re
import shlex
from collections.abc import Iterator
from pathlib import Path

import pytest

import flow_probe
import make_one_pdf_sample
import one_pdf_probe
import sync_one_pdf
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.wiring.docint_ingest import build_docint_pipeline

ROOT = Path(__file__).resolve().parents[2]

DOC = ROOT / "docs" / "one-pdf-journey.md"
OUTPUT = ROOT / "examples" / "one-pdf" / "output"
QUERIES = ROOT / "examples" / "one-pdf" / "queries"
EXAMPLE = ROOT / "examples" / "one-pdf"
PDF = EXAMPLE / "input" / "vendor-review.pdf"
GOLD = EXAMPLE / "gold"
BROWSER = ROOT / "scripts" / "capture_one_pdf_browser.py"
PROBE = "uv run python scripts/flow_probe.py"
CYPHER = "docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain <"
NOT_SHOWN = {"s01-pages"}  # writes an image, not text
EXPECTED_EXIT = {"s12-entity-eval": "1"}  # fails on purpose: the scanned page's obligation is a known miss
STAGES = [
    "the input PDF and its content types",
    "scan and intake",
    "parse into typed elements",
    "chunk and write the document graph",
    "embed and index",
    "extract entities and relations",
    "resolve entities",
    "load and schema in Neo4j",
    "present and visualize the graph",
    "retrieve",
    "answer with citations",
    "evaluate",
    "re-run, update and remove",
]
FIGURES = [
    "one-pdf-journey",
    *(f"one-pdf-{k}" for k in ("input", "scan", "parse", "chunk", "embed", "extract", "resolve", "load", "present")),
    *(f"one-pdf-{k}" for k in ("retrieve", "answer", "evaluate", "lifecycle")),
]
TYPES = [
    "Headings and sections",
    "Paragraphs",
    "Lists",
    "Tables",
    "Images and figures",
    "Captions",
    "Footnotes",
    "Links",
    "Multi-column text",
    "Scanned and OCR pages",
    "Equations",
    "Vector charts",
    "Header and footer",
]
TYPES_BY_QUESTION = [
    "Paragraph and heading",
    "List",
    "Table",
    "Figure (picture chart)",
    "Caption",
    "Footnote",
    "Link",
    "Two columns",
    "Scanned page",
    "Equation",
    "Vector chart",
    "Header and footer",
]
SHOTS = ["input-pages"]  # drawn by scripts/make_one_pdf_pages_image.py, for the light and the dark theme
GRAPH_SHOTS = [  # taken in Neo4j Browser for the light and the dark theme
    *(f"one-pdf-{k}-table" for k in ("keyword", "vector", "expansion")),
    *(f"one-pdf-{k}" for k in ("whole-graph", "schema", "lexical", "embedded", "entities-in-chunks")),
    *(f"one-pdf-{k}" for k in ("entity-network", "same-as", "communities", "keyword", "vector", "expansion")),
    *(f"one-pdf-{k}" for k in ("citation-path", "versions-two", "versions-one")),
]


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def _steps() -> dict[str, list[str]]:
    rows = [line.split("\t") for line in (OUTPUT / "steps.tsv").read_text("utf-8").splitlines()]
    return {r[0]: r[1:] for r in rows}


def _shown_commands() -> set[tuple[str, ...]]:
    blocks = re.findall(r"```bash\n(.*?)```", _doc(), re.S)
    return {tuple(shlex.split(line)) for b in blocks for line in b.splitlines() if line.strip()}


def _expected(args: list[str]) -> tuple[str, ...]:
    if args[0] == "P":
        return (*shlex.split(PROBE), *args[1:])
    if args[0] == "cypher":
        return (*shlex.split(CYPHER), args[1])
    return tuple(args)


def _saved(name: str) -> str:
    return (OUTPUT / f"{name}.txt").read_text("utf-8")


def test_the_saved_outputs_leave_out_the_stated_name_note_and_the_page_says_so() -> None:
    for folder in (OUTPUT, ROOT / "examples" / "flow" / "output"):
        for path in folder.glob("*.txt"):
            assert "note: asking as 'analyst'" not in path.read_text("utf-8"), path.name
    assert "the saved outputs below leave that line out" in _doc()


def test_the_document_shows_exactly_what_the_last_run_saved() -> None:
    assert sync_one_pdf.render(_doc()) == _doc(), "run scripts/sync_one_pdf.py"


def test_every_captured_step_exited_as_expected_and_is_shown_with_its_command() -> None:
    codes = dict(line.split("\t") for line in (OUTPUT / "exit-codes.tsv").read_text("utf-8").splitlines())
    steps = _steps()
    assert set(codes) == set(steps)
    assert {n: c for n, c in codes.items() if c != "0"} == EXPECTED_EXIT
    shown = _shown_commands()
    for name, args in steps.items():
        if name in NOT_SHOWN:
            continue
        assert f"<!-- output: {name} -->" in _doc(), f"{name} is captured but not shown"
        assert _expected(args) in shown, f"the command of {name} is not in the document: {_expected(args)}"
        assert _saved(name).strip(), f"{name} is empty"


def test_the_document_shows_only_steps_that_were_captured() -> None:
    assert set(re.findall(r"<!-- output: ([\w-]+) -->", _doc())) == set(_steps()) - NOT_SHOWN


def test_step_names_start_with_the_stage_they_belong_to_in_order() -> None:
    numbers = [int(name[1:3]) for name in _steps() if name[0] == "s"]
    assert set(numbers) == set(range(1, 14)) - {9}, "stage 9 is the screenshots, taken by the browser script"
    assert numbers == sorted(numbers) or numbers[-1] == 13, numbers


def _screenshot_queries() -> set[str]:
    return {f"{name}.cypher" for name in re.findall(r'_query\("([\w-]+)"\)', BROWSER.read_text("utf-8"))}


def test_every_query_file_is_used_by_a_step_or_a_screenshot_and_named_in_the_document() -> None:
    used = {Path(a).name for args in _steps().values() for a in args if a.endswith(".cypher")}
    used |= _screenshot_queries()
    assert {p.name for p in QUERIES.glob("*.cypher")} == used
    for name in used:
        assert name in _doc(), name


def test_the_figures_and_screenshots_exist_and_are_shown() -> None:
    for key in FIGURES:
        for theme in ("light", "dark"):
            assert (ROOT / "docs" / "images" / "one-pdf" / f"{key}-{theme}.svg").is_file(), key
            assert (ROOT / "docs" / "images" / "one-pdf" / f"{key}-{theme}.png").is_file(), key
            assert f"images/one-pdf/{key}-{theme}.svg" in _doc(), key
    for name in [*SHOTS, *GRAPH_SHOTS]:
        for theme in ("light", "dark"):
            path = f"images/one-pdf/{name}-{theme}.png"
            assert (ROOT / "docs" / path).is_file(), path
            assert f'"{path}"' in _doc(), path


def test_every_screenshot_of_the_script_is_listed_here() -> None:
    taken = set(re.findall(r'wb\.Shot\(\s*"([\w-]+)"', BROWSER.read_text("utf-8")))
    assert taken == set(GRAPH_SHOTS)


def test_the_page_has_the_thirteen_stages_in_order() -> None:
    heads = re.findall(r"^## Stage (\d+): (.+)$", _doc(), re.M)
    assert [(int(n), t) for n, t in heads] == list(enumerate(STAGES, 1))
    for n, title in enumerate(STAGES, 1):
        assert f"(#stage-{n}-" in _doc(), title


def test_the_sample_pdf_and_its_second_version_are_rebuilt_byte_for_byte(tmp_path: Path) -> None:
    make_one_pdf_sample.main(tmp_path / "input", tmp_path / "update")
    for folder, name in (("input", "input"), ("update", "update")):
        for file in ("vendor-review.pdf", "manifest.json"):
            assert (tmp_path / name / file).read_bytes() == (EXAMPLE / folder / file).read_bytes(), (folder, file)
    manifest = json.loads((EXAMPLE / "update" / "manifest.json").read_text("utf-8"))["documents"][0]
    assert (manifest["key"], manifest["version"], manifest["valid_from"]) == ("VENDOR-REVIEW", "2", "2026-12-01")


def test_the_gold_files_are_valid_and_cover_the_sample() -> None:
    for name in ("answers", "search", "entities", "content-types"):
        assert json.loads((GOLD / f"{name}.json").read_text("utf-8")), name
    types = json.loads((GOLD / "content-types.json").read_text("utf-8"))["questions"]
    assert len(types) == 12
    assert {q["type"] for q in types} == {t.lower() for t in TYPES_BY_QUESTION}


def test_the_coverage_table_names_every_content_type_once() -> None:
    table = _doc().split("The content-type coverage, in one table:")[1].split("Other limits")[0]
    rows = {m[1]: m[2] for m in re.finditer(r"^\| ([^|]+?) \| (handled[^|]*|partial|not handled[^|]*) \|", table, re.M)}
    assert list(rows) == TYPES
    for name in ("Links", "Equations", "Vector charts"):
        assert rows[name].startswith("not handled"), name


def test_the_content_type_by_stage_table_has_every_type_in_the_same_order() -> None:
    table = _doc().split("## Content types at every stage")[1].split("## What it does not do")[0]
    names = [m[1] for m in re.finditer(r"^\| ([^|]+?) \|", table, re.M)][1:]
    assert names == TYPES


def test_the_numbers_in_the_text_are_the_saved_ones() -> None:
    assert re.search(r"blocks: 27 \(", _saved("s03-source"))
    assert "27 elements" in _doc()
    assert len(_saved("s03-headings").splitlines()) == 6
    assert "Six headings were found" in _doc()
    assert len(re.findall(r"VENDOR-REVIEW@1:c\d{3}", _saved("s04-chunk-list"))) == 10
    assert "Ten chunks." in _doc()
    assert len(_saved("s08-trace-columns").splitlines()) == 11  # the header and ten entities
    assert "All ten\nentities of the page" in _doc()
    assert re.search(r"Mention\W+21\b", _saved("s08-counts"))
    assert re.search(r"Entity\W+15\b", _saved("s08-counts"))
    assert "21 mentions became 15 entities" in _doc()
    assert "mentions 21, facts 5" in _saved("s06-build")
    assert len(_saved("s07-communities").splitlines()) == 3  # the header and two communities
    assert len(_saved("s08-constraints").splitlines()) == 10  # the header and nine rules
    assert "10 chunks" in _saved("s04-ingest")


def test_the_retrieval_and_answer_claims_are_the_saved_ones() -> None:
    hybrid = _saved("s10-search-hybrid")
    assert "vector #10, keyword #2" in hybrid
    assert "ranked chunk `c010` tenth" in _doc()
    assert "p.3 c009" in _saved("s11-cite")
    assert _saved("s11-ask-decline").startswith("[COULD NOT ANSWER]")
    assert _saved("s11-ask-missed").startswith("[COULD NOT ANSWER]")
    for route in ("simple_fact", "linked", "counting", "sheet", "big_picture"):
        assert any(f"route: {route}" in _saved(n) for n in _steps() if n.startswith("s11-ask-")), route
    rows = {line.split("  ")[0].strip(): line for line in _saved("s11-by-type").splitlines()[1:]}
    assert list(rows) == [t.lower() for t in TYPES_BY_QUESTION]
    for kind in ("link", "equation", "header and footer"):
        assert " DECLINE " in rows[kind], kind


def test_the_evaluation_claims_are_the_saved_ones() -> None:
    assert "BELOW FLOOR" in _saved("s12-entity-eval")
    assert "Obligation" in _saved("s12-entity-eval").split("missed:")[1]
    assert "6 of 6 as expected" in _saved("s12-ask-eval")
    assert "2 of 2 as expected" in _saved("s12-canary")
    rerank = next(line for line in _saved("s12-search-eval").splitlines() if line.startswith("rerank (no context)"))
    assert rerank.split()[-2:] == ["1.00", "1.00"]


def test_the_lifecycle_restores_the_graph_it_started_from() -> None:
    assert _saved("s13-counts-again") == _saved("s08-counts")
    assert [line.split(", ")[0] for line in _saved("s13-counts-none").splitlines()[1:]] == ['"GraphRun"']
    two = _saved("s13-counts-two")
    assert '"Document", 2' in two
    assert "VENDOR-REVIEW@2" in _saved("s13-versions")
    assert "1 unchanged" in _saved("s13-reingest-same")
    assert "Why: the documents disagree" in _saved("s13-ask-versions")
    assert "[E1] Vendor Review 1" in _saved("s13-ask-as-of")
    assert "VENDOR-REVIEW@2" in _saved("s13-audit")


def test_every_chunk_id_named_in_the_text_exists() -> None:
    ids = set(re.findall(r"c\d{3}", _saved("s04-chunk-list")))
    prose = re.sub(r"<!-- output: [\w-]+ -->\n```\w*\n.*?```\n", "", _doc(), flags=re.S)
    named = set(re.findall(r"`(c\d{3})`", prose))
    assert named
    assert named <= ids, named - ids


def test_the_page_names_no_outside_publication_and_uses_no_em_dash() -> None:
    forbidden = re.compile("|".join(["arti" + "cle", "medi" + r"um\.com", "bl" + "og"]), re.I)
    files = [DOC, *QUERIES.glob("*.cypher"), *GOLD.glob("*.json"), ROOT / "scripts" / "capture_one_pdf.sh", BROWSER]
    for path in [*files, ROOT / "scripts" / "one_pdf_probe.py", ROOT / "scripts" / "visuals" / "one_pdf_stages.py"]:
        assert not forbidden.search(path.read_text("utf-8")), path.name
    assert "\u2014" not in _doc()


@pytest.fixture
def pdf_app() -> Iterator[App]:
    """The sample PDF read, chunked, indexed and graphed in memory (no OCR here, so the scanned page is empty)."""
    with build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct")) as app:
        app.docint.store.write(build_docint_pipeline().build(entries_from_folder(EXAMPLE / "input")))
        app.docint.search.indexer.index_all()
        app.docint.graph.service.build()
        yield app


def test_the_cite_probe_names_the_document_page_chunk_and_box(pdf_app: App) -> None:
    text = one_pdf_probe.cite(pdf_app, "Who supplies Sensor-Y?")
    assert "rung: ANSWER" in text
    assert "path: linked" in text
    assert "VENDOR-REVIEW@1 p.3 c009 box (" in text
    assert "<5. Terms in two columns>" in text


def test_the_cite_probe_shows_related_chunks_for_a_decline(pdf_app: App) -> None:
    text = one_pdf_probe.cite(pdf_app, "What is the capital of France?")
    assert "rung: DECLINE" in text
    assert "[E" not in text


def test_the_by_type_probe_asks_one_question_for_each_content_type(pdf_app: App) -> None:
    questions = json.loads((GOLD / "content-types.json").read_text("utf-8"))["questions"]
    lines = one_pdf_probe.by_type(pdf_app, questions).splitlines()
    assert len(lines) == 13
    assert lines[0].split()[:3] == ["content", "type", "rung"]
    by_type = {q["type"]: line for q, line in zip(questions, lines[1:], strict=True)}
    assert "p.1 c001" in by_type["paragraph and heading"]
    assert "p.1 c003" in by_type["table"]
    assert "p.3 c009" in by_type["two columns"]
    for kind in ("link", "equation", "header and footer"):
        assert " DECLINE " in by_type[kind], kind


def test_the_probe_main_runs_both_commands(
    pdf_app: App, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Keep:
        def __enter__(self) -> App:
            return pdf_app

        def __exit__(self, *exc: object) -> None:
            return None

    assert one_pdf_probe.main(["cite", "Who supplies Sensor-Y?"], make_app=_Keep) == 0  # type: ignore[arg-type]
    assert "c009" in capsys.readouterr().out
    assert one_pdf_probe.main(["by-type", str(GOLD / "content-types.json")], make_app=_Keep) == 0  # type: ignore[arg-type]
    assert "scanned page" in capsys.readouterr().out
    monkeypatch.setattr(one_pdf_probe, "build_app", lambda _settings: pdf_app)
    assert isinstance(one_pdf_probe._app(), App)


def test_the_probe_intake_and_links_commands_read_the_sample(capsys: pytest.CaptureFixture[str]) -> None:
    assert flow_probe.main(["intake", str(PDF)]) == 0
    out = capsys.readouterr().out
    assert "true_type" in out
    assert "pdf" in out
    assert flow_probe.main(["links", str(PDF)]) == 0
    assert "https://example.com/acme-supply-agreement" in capsys.readouterr().out


def test_the_sample_has_each_content_type_the_page_traces(capsys: pytest.CaptureFixture[str]) -> None:
    assert flow_probe.main(["blocks", str(PDF)]) == 0
    text = capsys.readouterr().out
    for kind in ("heading", "paragraph", "list", "table", "figure", "header", "footer"):
        assert f'"kind": "{kind}"' in text, kind
    assert '"kind": "equation"' not in text, "a PDF equation is a paragraph; update the page if that changes"
    assert "score = 0.6 * spend + 0.4 * incidents" in text
    for words in ("Table 1.", "Figure 1.", "Orion Limited"):
        assert words in text, words


def test_the_page_is_linked_from_the_docs_index_and_the_readme() -> None:
    assert "one-pdf-journey.md" in (ROOT / "docs" / "README.md").read_text("utf-8")
    assert "docs/one-pdf-journey.md" in (ROOT / "README.md").read_text("utf-8")
