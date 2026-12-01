"""Behavior every corpus store must share (in memory and Neo4j)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from kg_poc.docint.corpus import entries_from_folder
from kg_poc.docint.model import CorpusBuild
from kg_poc.docint.ports import DocStore
from kg_poc.wiring.docint_ingest import build_docint_pipeline

CORPUS = Path(__file__).resolve().parents[2] / "data" / "docint" / "corpus"


def sample_build() -> CorpusBuild:
    return build_docint_pipeline().build(entries_from_folder(CORPUS))


def check_docstore_contract(store: DocStore) -> None:
    store.reset_all()
    store.ensure_schema()
    build = sample_build()
    assert build.documents
    store.write(build)
    # the store holds exactly what was built, and the integrity rules hold
    assert store.counts() == build.counts()
    assert store.problems() == []
    assert store.next_links() == len(build.chunks) - len(build.documents)
    # writing the same corpus again replaces it and never duplicates
    store.write(build)
    assert store.counts() == build.counts()
    # versions: the old version stays, and a date picks the one that was valid
    ids = [d.id for d in store.documents()]
    assert "ACME-SUPPLY@1" in ids
    assert "ACME-SUPPLY@2" in ids
    march = [d.id for d in store.documents(as_of="2026-03-15") if d.key == "PROCUREMENT-POLICY"]
    assert march == ["PROCUREMENT-POLICY@1"]
    august = [d.id for d in store.documents(as_of="2026-08-01") if d.key == "ACME-SUPPLY"]
    assert august == ["ACME-SUPPLY@2"]
    # chunks come back in reading order, each with its where-am-I line, page and kind
    chunks = store.chunks("ACME-SUPPLY@1")
    assert [c.order for c in chunks] == sorted(c.order for c in chunks)
    assert all(c.context_line.startswith("Acme Supply Agreement") and c.page >= 1 for c in chunks)
    assert any(c.kind == "table_summary" for c in chunks)
    assert any(c.hidden and c.kind == "comment" for c in chunks)
    # tables, figures and forms come back whole, with their page, box and quality
    expected = sorted((a for a in build.artifacts if a.doc_id == "ACME-SUPPLY@1"), key=lambda a: a.id)
    assert expected
    assert store.artifacts("ACME-SUPPLY@1") == expected
    assert store.artifacts("NOPE@1") == []
    # changing one document replaces only that document
    one = replace(build, documents=build.documents[:1], sections=(), chunks=(), artifacts=())
    store.write(one)
    assert store.chunks(build.documents[0].id) == []
    assert store.chunks("ACME-SUPPLY@2")
    # deleting a document takes its sections, chunks and artifacts with it and leaves the rest whole
    store.write(build)
    store.delete_document("ACME-SUPPLY@1")
    assert "ACME-SUPPLY@1" not in [d.id for d in store.documents()]
    assert store.chunks("ACME-SUPPLY@1") == []
    assert store.artifacts("ACME-SUPPLY@1") == []
    assert store.chunks("ACME-SUPPLY@2")
    assert store.problems() == []
    store.delete_document("NOPE@1")
    # the access rules of one document change in place; its other metadata and its chunks stay
    before = next(d for d in store.documents() if d.id == "VENDOR-RISKS@1")
    store.set_acl("VENDOR-RISKS@1", ["group:risk"])
    after = next(d for d in store.documents() if d.id == "VENDOR-RISKS@1")
    assert after.acl == ("group:risk",)
    assert [m for m in after.metadata if m[0] != "acl"] == [m for m in before.metadata if m[0] != "acl"]
    assert store.chunks("VENDOR-RISKS@1")
    try:
        store.set_acl("NOPE@1", ["public"])
    except KeyError:
        pass
    else:
        raise AssertionError("set_acl on an unknown document must raise KeyError")
    store.reset_all()
    assert store.counts()["Document"] == 0
