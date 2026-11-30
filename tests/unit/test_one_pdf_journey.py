"""docs/one-pdf-journey.md shows what the last real run of scripts/capture_one_pdf.sh saved, and says what is true."""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import flow_probe  # noqa: E402
import make_one_pdf_sample  # noqa: E402
import sync_one_pdf  # noqa: E402

DOC = ROOT / "docs" / "one-pdf-journey.md"
OUTPUT = ROOT / "examples" / "one-pdf" / "output"
QUERIES = ROOT / "examples" / "one-pdf" / "queries"
PDF = ROOT / "examples" / "one-pdf" / "input" / "vendor-review.pdf"
PROBE = "uv run python scripts/flow_probe.py"
CYPHER = "docker compose exec -T neo4j cypher-shell -u neo4j -p kgpoc-local-only --format plain <"
NOT_SHOWN = {"j01-pages"}  # writes an image, not text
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
IMAGES = [
    "images/one-pdf-journey-light.svg",
    "images/one-pdf-journey-dark.svg",
    "images/one-pdf/input-pages.png",
    "images/one-pdf/one-pdf-lexical.png",
    "images/one-pdf/one-pdf-entities-in-chunks.png",
    "images/one-pdf/one-pdf-entity-network.png",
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


def test_the_document_shows_exactly_what_the_last_run_saved() -> None:
    assert sync_one_pdf.render(_doc()) == _doc(), "run scripts/sync_one_pdf.py"


def test_every_captured_step_exited_zero_and_is_shown_with_its_command() -> None:
    codes = dict(line.split("\t") for line in (OUTPUT / "exit-codes.tsv").read_text("utf-8").splitlines())
    steps = _steps()
    assert set(codes) == set(steps)
    assert {n: c for n, c in codes.items() if c != "0"} == {}
    shown = _shown_commands()
    for name, args in steps.items():
        if name in NOT_SHOWN:
            continue
        assert f"<!-- output: {name} -->" in _doc(), f"{name} is captured but not shown"
        assert _expected(args) in shown, f"the command of {name} is not in the document: {_expected(args)}"
        assert _saved(name).strip(), f"{name} is empty"


def test_the_document_shows_only_steps_that_were_captured() -> None:
    assert set(re.findall(r"<!-- output: ([\w-]+) -->", _doc())) == set(_steps()) - NOT_SHOWN


def test_every_query_file_is_used_by_a_step_or_a_screenshot_and_named_in_the_document() -> None:
    used = {Path(a).name for args in _steps().values() for a in args if a.endswith(".cypher")}
    used |= {"view-lexical.cypher", "view-entities-in-chunks.cypher", "view-entity-network.cypher"}
    assert {p.name for p in QUERIES.glob("*.cypher")} == used
    for name in used:
        assert name in _doc(), name


def test_the_figures_and_screenshots_exist_and_are_shown() -> None:
    for image in IMAGES:
        assert (ROOT / "docs" / image).is_file(), image
        assert f"({image})" in _doc() or f'"{image}"' in _doc(), image
    assert (ROOT / "docs" / "images" / "one-pdf-journey-light.png").is_file()
    assert (ROOT / "docs" / "images" / "one-pdf-journey-dark.png").is_file()


def test_the_sample_pdf_is_rebuilt_byte_for_byte(tmp_path: Path) -> None:
    make_one_pdf_sample.main(tmp_path)
    assert (tmp_path / "vendor-review.pdf").read_bytes() == PDF.read_bytes()
    assert (tmp_path / "manifest.json").read_bytes() == (PDF.parent / "manifest.json").read_bytes()


def test_the_coverage_table_names_every_content_type_once() -> None:
    table = _doc().split("The content-type coverage, in one table:")[1].split("Other limits")[0]
    rows = {m[1]: m[2] for m in re.finditer(r"^\| ([^|]+?) \| (handled[^|]*|partial|not handled[^|]*) \|", table, re.M)}
    assert list(rows) == TYPES
    for name in ("Links", "Equations", "Vector charts"):
        assert rows[name].startswith("not handled"), name


def test_the_numbers_in_the_text_are_the_saved_ones() -> None:
    source = _saved("j03-source")
    assert re.search(r"blocks: 27 \(", source)
    assert "27 elements" in _doc()
    assert len(_saved("j03-headings").splitlines()) == 6
    assert "Six headings were found" in _doc()
    assert len(re.findall(r"VENDOR-REVIEW@1:c\d{3}", _saved("j04-chunk-list"))) == 10
    assert "Ten chunks." in _doc()
    assert len(_saved("j08-columns").splitlines()) == 11  # the header and ten entities
    assert "All ten\nentities of the page" in _doc()
    assert re.search(r"Mention\W+21\b", _saved("j06-counts"))
    assert re.search(r"Entity\W+15\b", _saved("j06-counts"))
    assert len(_saved("j05-communities").splitlines()) == 3  # the header and two communities


def test_every_chunk_id_named_in_the_text_exists() -> None:
    ids = set(re.findall(r"c\d{3}", _saved("j04-chunk-list")))
    prose = re.sub(r"<!-- output.*?```\n(?:.*?\n)*?```", "", _doc(), flags=re.S)
    named = set(re.findall(r"`(c\d{3})`", prose))
    assert named
    assert named <= ids, named - ids


def test_the_page_names_no_outside_publication_and_uses_no_em_dash() -> None:
    forbidden = re.compile("|".join(["arti" + "cle", "medi" + r"um\.com", "bl" + "og"]), re.I)
    for path in [DOC, *QUERIES.glob("*.cypher"), ROOT / "scripts" / "capture_one_pdf.sh"]:
        assert not forbidden.search(path.read_text("utf-8")), path.name
    assert "\u2014" not in _doc()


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
