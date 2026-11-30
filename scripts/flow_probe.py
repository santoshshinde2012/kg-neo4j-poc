"""Show what one step of the document flow does to one input, using the same code the CLI uses and no database.

The flow guides in docs/flow/ capture these outputs (scripts/capture_flow.sh). Each command is also a plain way to ask
"what would the system make of this file?" without storing anything.

    uv run python scripts/flow_probe.py describe FILE...      name, size, hash and the first lines of a text file
    uv run python scripts/flow_probe.py peek FILE             the raw text inside a Word, PowerPoint, Excel or PDF file
    uv run python scripts/flow_probe.py detect FILE...        the true type found from the content, beside the extension
    uv run python scripts/flow_probe.py intake FILE...        the malware scanner, hash, true type and any stop reason
    uv run python scripts/flow_probe.py links FILE            the link addresses stored in a PDF, by page
    uv run python scripts/flow_probe.py source FILE...        true type, reader and the kinds of block found
    uv run python scripts/flow_probe.py blocks FILE [--kinds a,b] [--page N]   the blocks themselves, as JSON lines
    uv run python scripts/flow_probe.py intake-demo [--only detect|malware]   the front door on files made on the spot
    uv run python scripts/flow_probe.py acl FOLDER            the access rules captured for each document
    uv run python scripts/flow_probe.py ocr FILE [--page N]   the OCR engine and what it read on a page (default 3)
    uv run python scripts/flow_probe.py legacy                a .doc made with textutil and read back
    uv run python scripts/flow_probe.py vision FILE           which chart readers are active and what they found
    uv run python scripts/flow_probe.py ontology              the classes and relations extraction may use
    uv run python scripts/flow_probe.py unified FOLDER        documents and sections built from a folder
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from pypdf import PdfReader

from kg_poc.composition import build_app
from kg_poc.config import Settings
from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.graph.ontology import ONTOLOGY
from kg_poc.docint.model import Block
from kg_poc.docint.registry import UnsupportedFormatError
from kg_poc.wiring.docint_ingest import chart_interpreters_for, ocr_for, scanner_for

ROOT = Path(__file__).resolve().parent.parent
EICAR = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def _settings() -> Settings:
    return replace(Settings.from_env(), backend="memory", passage_store="memory-keyword")


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def _block_json(b: Block) -> dict[str, object]:
    out: dict[str, object] = {"kind": b.kind.value, "page": b.page}
    if b.level:
        out["level"] = b.level
    if b.box:
        out["box"] = [round(v, 2) for v in b.box]
    out["text"] = b.text if len(b.text) <= 110 else b.text[:107] + "..."
    if b.rows:
        out["rows"] = [list(r) for r in b.rows]
    if b.points:
        out["points"] = [[label, value] for label, value in b.points]
    if b.caption:
        out["caption"] = b.caption
    if b.quality is not None:
        out["ocr_confidence"] = round(b.quality, 2)
    if b.hidden:
        out["hidden"] = True
    out["parser"] = b.parser
    return out


def cmd_describe(files: list[Path], lines: int = 14) -> int:
    for path in files:
        data = path.read_bytes()
        print(f"{_rel(path)}  ({len(data):,} bytes, sha256 {hashlib.sha256(data).hexdigest()[:12]})")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            print("  binary file; the next step shows what is read from it")
            continue
        shown = text.splitlines()[:lines]
        print("\n".join(f"  | {line}" for line in shown))
        if len(text.splitlines()) > lines:
            print(f"  | ... ({len(text.splitlines()) - lines} more lines)")
    return 0


OFFICE_TEXT = {  # container member -> the tag that holds its text runs
    ".pptx": ("ppt/slides/slide", r"<a:t>([^<]*)</a:t>"),
    ".docx": ("word/document", r"<w:t[^>]*>([^<]*)</w:t>"),
    ".xlsx": ("xl/sharedStrings", r"<t[^>]*>([^<]*)</t>"),
}


def cmd_peek(path: Path, limit: int = 12) -> int:
    """Print what is inside the file before any reader touches it: container members and raw text runs."""
    size = path.stat().st_size
    print(f"{_rel(path)}  ({size:,} bytes)")
    if path.suffix in OFFICE_TEXT:
        prefix, pattern = OFFICE_TEXT[path.suffix]
        with zipfile.ZipFile(path) as z:
            members = z.namelist()
            print(f"  a zip container with {len(members)} parts, for example: {', '.join(members[:4])}")
            runs: list[str] = []
            for name in members:
                if name.startswith(prefix) and name.endswith(".xml"):
                    runs += re.findall(pattern, z.read(name).decode("utf-8"))
        print(f"  raw text runs ({len(runs)}):")
        for run in runs[:limit]:
            print(f"  | {run}")
        if len(runs) > limit:
            print(f"  | ... ({len(runs) - limit} more)")
        return 0
    if path.suffix == ".pdf":
        from pypdf import PdfReader  # noqa: PLC0415 - only this command needs it

        reader = PdfReader(path)
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            fields = [a.get_object().get("/T") for a in page.get("/Annots", [])]
            print(
                f"  page {number}: {len(text)} characters of text, {len(page.images)} picture(s), form fields: {fields}"
            )
            for line in text.splitlines()[:limit]:
                print(f"  | {line}")
        return 0
    return cmd_describe([path])


def cmd_detect(files: list[Path]) -> int:
    """Print the type the front door finds from each file's content, with any note about the extension."""
    with build_app(_settings()) as app:
        assert app.docint is not None
        for path in files:
            intake = app.docint.pipeline.inspect(path)
            row = {"file": path.name, "extension": path.suffix or "none", "true_type": intake.doc_type}
            print(json.dumps({**row, "notes": list(intake.notes), "stopped": intake.stop_reason}))
    return 0


def cmd_intake(files: list[Path]) -> int:
    """Print the scanner in use, then the hash, true type and any stop reason the front door finds for each file."""
    settings = _settings()
    scanner = scanner_for(settings)
    print(f"malware scanner: {scanner.name if scanner else 'none installed (local signature check only)'}")
    with build_app(settings) as app:
        assert app.docint is not None
        for path in files:
            intake = app.docint.pipeline.inspect(path)
            row = {"file": path.name, "true_type": intake.doc_type, "sha256": intake.sha256[:12]}
            print(json.dumps({**row, "notes": list(intake.notes), "stopped": intake.stop_reason}))
    return 0


def cmd_links(path: Path) -> int:
    """Print every link address stored in a PDF (link annotations), by page. The readers do not use them."""
    reader = PdfReader(str(path))
    found = 0
    for number, page in enumerate(reader.pages, 1):
        for annotation in page.get("/Annots") or []:
            action = annotation.get_object().get("/A")
            uri = action.get_object().get("/URI") if action is not None else None
            if uri:
                found += 1
                print(json.dumps({"page": number, "uri": str(uri)}))
    if not found:
        print("no link addresses in this file")
    return 0


def cmd_source(files: list[Path]) -> int:
    with build_app(_settings()) as app:
        assert app.docint is not None
        for path in files:
            intake = app.docint.pipeline.inspect(path)
            name, result = app.docint.pipeline.read_blocks(path)
            kinds = Counter(b.kind.value for b in result.blocks)
            summary = ", ".join(f"{k} {n}" for k, n in sorted(kinds.items()))
            print(_rel(path))
            print(f"  true type: {intake.doc_type}   reader: {name}   blocks: {len(result.blocks)} ({summary})")
            for w in result.warnings:
                print(f"  warning: {w}")
    return 0


def cmd_blocks(path: Path, kinds: set[str], page: int | None) -> int:
    with build_app(_settings()) as app:
        assert app.docint is not None
        _, result = app.docint.pipeline.read_blocks(path)
    for b in result.blocks:
        if (not kinds or b.kind.value in kinds) and (page is None or b.page == page):
            print(json.dumps(_block_json(b), ensure_ascii=False))
    for w in result.warnings:
        print(json.dumps({"warning": w}))
    return 0


def cmd_intake_demo(which: str = "all") -> int:
    settings = _settings()
    scanner = scanner_for(settings)
    print(f"malware scanner: {scanner.name if scanner else 'none installed (local signature check only)'}")
    pdf = ROOT / "examples" / "flow" / "input" / "vendor-risk-review.pdf"
    with build_app(settings) as app, tempfile.TemporaryDirectory() as tmp:
        assert app.docint is not None
        work = Path(tmp)
        contract = ROOT / "examples" / "flow" / "input" / "acme-supply-agreement-v2.md"
        cases = {
            "vendor-risk-review.pdf": pdf,
            "acme-supply-agreement-v2.md": contract,
            "renamed-scan.png": _copy(pdf, work / "renamed-scan.png"),
            "invoice.txt": _write(work / "invoice.txt", EICAR),
            "tool.pdf": _write(work / "tool.pdf", "MZ" + "\x90" * 40),
        }
        keep = {
            "detect": ("vendor-risk-review.pdf", "acme-supply-agreement-v2.md", "renamed-scan.png"),
            "malware": ("vendor-risk-review.pdf", "invoice.txt", "tool.pdf"),
            "all": tuple(cases),
        }[which]
        cases = {k: v for k, v in cases.items() if k in keep}
        for label, path in cases.items():
            intake = app.docint.pipeline.inspect(path)
            print(
                json.dumps(
                    {
                        "file": label,
                        "true_type": intake.doc_type,
                        "sha256": intake.sha256[:12],
                        "notes": list(intake.notes),
                        "stopped": intake.stop_reason,
                    },
                    ensure_ascii=False,
                )
            )
    return 0


def _copy(src: Path, dst: Path) -> Path:
    shutil.copyfile(src, dst)
    return dst


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="latin-1")
    return path


def cmd_legacy() -> int:
    textutil = shutil.which("textutil")
    if textutil is None:
        print("textutil is not installed here, so there is no .doc to convert; LibreOffice would do the same job")
        return 0
    source = ROOT / "data" / "docint" / "types" / "supply-agreement.docx"
    with build_app(_settings()) as app, tempfile.TemporaryDirectory() as tmp:
        assert app.docint is not None
        target = Path(tmp) / "supply-agreement.doc"
        subprocess.run([textutil, "-convert", "doc", "-output", str(target), str(source)], check=True)  # noqa: S603
        intake = app.docint.pipeline.inspect(target)
        print(f"made supply-agreement.doc from {_rel(source)} with textutil; true type: {intake.doc_type}")
        try:
            name, result = app.docint.pipeline.read_blocks(target)
        except UnsupportedFormatError as exc:
            print(f"stopped: {exc}")
            return 0
        print(f"reader: {name}")
        for w in result.warnings:
            print(f"warning: {w}")
        for b in result.blocks[:4]:
            print(json.dumps(_block_json(b), ensure_ascii=False))
    return 0


def cmd_vision(path: Path) -> int:
    settings = _settings()
    ocr = ocr_for(settings)
    names = [type(c).__name__ for c in chart_interpreters_for(settings)]
    print(f"vision model (KG_VISION_MODEL): {settings.vision_model or 'not set'}")
    print(f"chart readers, in order: {', '.join(names)}")
    print(f"OCR engine (KG_OCR={settings.ocr_engine}): {type(ocr).__name__}")
    return cmd_blocks(path, {"figure"}, 2)


def cmd_acl(folder: Path) -> int:
    with build_app(_settings()) as app:
        assert app.docint is not None
        build = app.docint.pipeline.build(entries_from_folder(folder))
    for d in build.documents:
        print(json.dumps({"id": d.id, "access_rules": list(d.acl)}))
    return 0


def cmd_ocr(path: Path, page: int = 3) -> int:
    settings = _settings()
    print(f"OCR engine (KG_OCR={settings.ocr_engine}): {type(ocr_for(settings)).__name__}")
    return cmd_blocks(path, set(), page)


def cmd_ontology() -> int:
    print(ONTOLOGY.prompt())
    return 0


def cmd_unified(folder: Path) -> int:
    with build_app(_settings()) as app:
        assert app.docint is not None
        build = app.docint.pipeline.build(entries_from_folder(folder))
    for d in build.documents:
        print(
            json.dumps(
                {
                    "id": d.id,
                    "title": d.title,
                    "type": d.doc_type,
                    "parser": d.parser,
                    "valid_from": d.valid_from,
                    "valid_to": d.valid_to,
                    "sha256": d.sha256[:12],
                    "access_rules": list(d.acl),
                    "personal_data_masked": d.pii_masked,
                },
                ensure_ascii=False,
            )
        )
        for s in (x for x in build.sections if x.doc_id == d.id):
            print(f"  {s.id}  level {s.level}  page {s.page_start}  {s.title}")
    for note in build.notes:
        print(f"note: {note}")
    for r in build.review:
        print(f"review: {r.doc_id}: {r.reason}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("describe").add_argument("files", nargs="+", type=Path)
    sub.add_parser("detect").add_argument("files", nargs="+", type=Path)
    sub.add_parser("peek").add_argument("file", type=Path)
    sub.add_parser("intake").add_argument("files", nargs="+", type=Path)
    sub.add_parser("links").add_argument("file", type=Path)
    sub.add_parser("source").add_argument("files", nargs="+", type=Path)
    b = sub.add_parser("blocks")
    b.add_argument("file", type=Path)
    b.add_argument("--kinds", default="")
    b.add_argument("--page", type=int)
    sub.add_parser("intake-demo").add_argument("--only", choices=("detect", "malware", "all"), default="all")
    sub.add_parser("acl").add_argument("folder", type=Path)
    o = sub.add_parser("ocr")
    o.add_argument("file", type=Path)
    o.add_argument("--page", type=int, default=3)
    sub.add_parser("legacy")
    sub.add_parser("vision").add_argument("file", type=Path)
    sub.add_parser("ontology")
    sub.add_parser("unified").add_argument("folder", type=Path)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    run: dict[str, Callable[[], int]] = {
        "describe": lambda: cmd_describe(a.files),
        "detect": lambda: cmd_detect(a.files),
        "peek": lambda: cmd_peek(a.file),
        "intake": lambda: cmd_intake(a.files),
        "links": lambda: cmd_links(a.file),
        "source": lambda: cmd_source(a.files),
        "blocks": lambda: cmd_blocks(a.file, {k for k in a.kinds.split(",") if k}, a.page),
        "intake-demo": lambda: cmd_intake_demo(a.only),
        "acl": lambda: cmd_acl(a.folder),
        "ocr": lambda: cmd_ocr(a.file, a.page),
        "legacy": cmd_legacy,
        "vision": lambda: cmd_vision(a.file),
        "ontology": cmd_ontology,
        "unified": lambda: cmd_unified(a.folder),
    }
    return run[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
