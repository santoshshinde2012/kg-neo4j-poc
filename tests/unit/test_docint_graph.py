"""The entity graph: ontology, checker, extractors, cache, resolution layers, references, service and CLI."""

from __future__ import annotations

import json
import urllib.error
from dataclasses import replace
from pathlib import Path

import pytest

from kg_poc.cli import _parser, _run
from kg_poc.cli_docs import docs_graph as _docs_graph
from kg_poc.composition import App, build_app
from kg_poc.config import Settings
from kg_poc.docint.graph.cache import CachedExtractor, FileExtractionCache, MemoryExtractionCache, cache_key
from kg_poc.docint.graph.checker import OntologyChecker
from kg_poc.docint.graph.evaluation import GoldItem, evaluate, load_gold
from kg_poc.docint.graph.evaluation import render as render_evaluation
from kg_poc.docint.graph.extractors.gazetteer import load_gazetteer
from kg_poc.docint.graph.extractors.llm import OllamaExtractor
from kg_poc.docint.graph.extractors.rules import RuleExtractor
from kg_poc.docint.graph.model import (
    Decision,
    ExtractedEntity,
    ExtractedRelation,
    ExtractionError,
    ExtractionResult,
    Mention,
)
from kg_poc.docint.graph.ontology import ONTOLOGY
from kg_poc.docint.graph.refs import RegexReferenceLinker
from kg_poc.docint.graph.resolution.layers import LayeredResolver, RuleJudge
from kg_poc.docint.graph.resolution.names import clean_name, similarity, split_suffix
from kg_poc.docint.graph.resolution.state import Candidate
from kg_poc.docint.model import Chunk, DocumentRecord, Section
from kg_poc.wiring.docint_graph import default_resolution_layers, extractor_for
from tests.contracts.docstore_contract import CORPUS, sample_build


def _ent(name: str, label: str = "Organization", confidence: float = 0.9, sentence: str = "s") -> ExtractedEntity:
    return ExtractedEntity(name, label, confidence, sentence)


def _rel(  # noqa: PLR0917
    src: str, kind: str, dst: str, sl: str, tl: str, confidence: float = 0.9, related: str = ""
) -> ExtractedRelation:
    return ExtractedRelation(src, sl, kind, dst, tl, confidence, "s", related)


# ---- ontology and checker -------------------------------------------------------------------------------------


def test_the_ontology_has_thirteen_classes_and_prompts_a_model_with_them() -> None:
    assert len(ONTOLOGY.class_names()) == 13
    text = ONTOLOGY.prompt()
    assert "SUPPLIES (Organization -> Product)" in text
    assert "located_in" in text
    assert ONTOLOGY.relation("NOPE") is None
    assert ONTOLOGY.allows("PARTY_TO", "Organization", "Contract")
    assert not ONTOLOGY.allows("PARTY_TO", "Contract", "Organization")


def test_the_checker_keeps_what_the_ontology_allows_and_lists_the_rest_with_reasons() -> None:
    checker = OntologyChecker(ONTOLOGY)
    result = ExtractionResult(
        entities=(
            _ent("Acme Corp"),
            _ent("Acme Corp", confidence=0.95),  # the better duplicate wins
            _ent("Supply Agreement", "Contract"),
            _ent("Widget-X", "Product", 0.6),  # kept, will be marked low confidence later
            _ent(""),
            _ent("x" * 81),
            _ent("Moon Base", "Planet"),
            _ent("Maybe Corp", confidence=0.4),
        ),
        relations=(
            _rel("Acme Corp", "PARTY_TO", "Supply Agreement", "Organization", "Contract"),
            _rel("Acme Corp", "PARTY_TO", "Supply Agreement", "Organization", "Contract"),  # duplicate
            _rel("Acme Corp", "OWNS_ALL", "Supply Agreement", "Organization", "Contract"),  # unknown relation
            _rel("Acme Corp", "PARTY_TO", "Ghost", "Organization", "Contract"),  # missing endpoint
            _rel("Supply Agreement", "PARTY_TO", "Acme Corp", "Contract", "Organization"),  # wrong direction
            _rel("Acme Corp", "HAS_CLAUSE", "Widget-X", "Organization", "Product"),  # wrong pair
            _rel("Acme Corp", "RELATED_TO", "Widget-X", "Organization", "Product", related="likes"),  # no kind
            _rel("Acme Corp", "RELATED_TO", "Widget-X", "Organization", "Product", 0.3, "owns"),  # weak
            _rel("Acme Corp", "RELATED_TO", "Widget-X", "Organization", "Product", 0.9, "owns"),
        ),
    )
    kept, dropped = checker.check(result, "c1")
    assert {(e.label, e.name) for e in kept.entities} == {
        ("Organization", "Acme Corp"),
        ("Contract", "Supply Agreement"),
        ("Product", "Widget-X"),
    }
    assert [r.type for r in kept.relations] == ["PARTY_TO", "RELATED_TO"]
    reasons = " | ".join(d.reason for d in dropped)
    for expected in (
        "empty name",
        "longer than 80",
        "unknown class 'Planet'",
        "below 0.50",
        "unknown relation 'OWNS_ALL'",
        "endpoint is missing",
        "wrong direction",
        "not allowed for HAS_CLAUSE",
        "needs a type from the list",
    ):
        assert expected in reasons
    assert all(d.chunk_id == "c1" for d in dropped)


# ---- extractors -----------------------------------------------------------------------------------------------


def test_the_rule_extractor_reads_parties_products_obligations_and_places() -> None:
    text = (
        "This contract is between Acme Corp and A.B.C. Ltd for Project Orion. The Supplier provides Widget-X units "
        "at the Orion site in the EU region. Either party may end this contract with 30 days written notice. "
        "Orders above USD 10,000 need approval. Contact: Priya Nair. GDPR applies."
    )
    result = RuleExtractor().extract(text, "Supplier Services Contract > 2. Notice period (page 1)")
    found = {(e.label, e.name) for e in result.entities}
    assert {
        ("Organization", "Acme Corp"),
        ("Organization", "A.B.C. Ltd"),
        ("Project", "Project Orion"),
        ("Product", "Widget-X"),
        ("Location", "Orion site"),
        ("Location", "EU"),
        ("Obligation", "30 days written notice"),
        ("Amount", "USD 10,000"),
        ("Person", "Priya Nair"),
        ("Regulation", "GDPR"),
        ("Clause", "Supplier Services Contract: Notice period"),
    } <= found
    relations = {(r.source, r.type, r.target): r.confidence for r in result.relations}
    assert relations[("Acme Corp", "PARTY_TO", "Supplier Services Contract")] == 0.9
    assert relations[("A.B.C. Ltd", "SUPPLIES", "Widget-X")] == 0.65  # inferred from the order of the parties
    assert ("Supplier Services Contract", "GOVERNED_BY", "GDPR") in relations
    assert ("Orion site", "RELATED_TO", "EU") in relations
    assert any(t == "HAS_OBLIGATION" for _, t, _ in relations)
    kept, dropped = OntologyChecker(ONTOLOGY).check(result)
    assert not dropped
    assert len(kept.entities) == len(set(found))


def test_the_rule_extractor_reads_risks_departments_prices_and_vendor_rows() -> None:
    risks = (
        "- Single-source supply: Widget-X comes only from ABC Ltd.\n"
        "- Short notice periods (30 and 45 days) hurt.\n- Late delivery is reported."
    )
    names = {
        e.name for e in RuleExtractor().extract(risks, "Vendor Risk Register > Risks").entities if e.label == "Risk"
    }
    assert names == {"Single-source supply", "Short notice periods", "Late delivery"}
    row = "Widget-X | Procurement | Legal |"
    assert {
        e.name
        for e in RuleExtractor().extract(row, "Vendor Risk Register > Actions").entities
        if e.label == "Department"
    } == {
        "Procurement",
        "Legal",
    }
    move = "The agreement moved Widget-X from USD 12.00 to USD 13.50 on 1 July."
    assert any(r.related_kind == "costs" for r in RuleExtractor().extract(move, "Notes").relations)
    vendor = RuleExtractor().extract(
        "ABC Limited | GB123456789 | procurement@abc.example", "Vendor Master Data > Vendors"
    )
    org = vendor.entities[0]
    assert ("tax_id", "GB123456789") in org.ids
    assert ("domain", "abc.example") in org.ids
    assert RuleExtractor().extract("   ", "Plain").entities == ()
    assert "supplies" in RuleExtractor().extract("Globex Inc supplies Sensor-Y.", "Notes").relations[0].type.lower()


def test_a_vocabulary_names_vendors_without_a_legal_suffix_and_leaves_other_uses_alone(tmp_path: Path) -> None:
    vocab = tmp_path / "vocabulary.json"
    vocab.write_text(json.dumps({"about": "x", "Organization": ["Globex", "Orion"]}), encoding="utf-8")
    ruled = RuleExtractor(load_gazetteer(vocab))

    def orgs(text: str, title: str = "Notes") -> set[str]:
        return {e.name for e in ruled.extract(text, title).entities if e.label == "Organization"}

    assert orgs("Globex | Medium") == {"Globex"}
    assert orgs("Orion carries the highest risk.") == {"Orion"}
    assert orgs("Project Orion starts in May. The Orion site opens.") == set()
    assert orgs("Globex Inc supplies Sensor-Y.") == {"Globex Inc"}
    assert RuleExtractor().extract("Globex | Medium", "Notes").entities == ()
    assert load_gazetteer(tmp_path / "missing.json").entries == ()


def test_a_supplies_line_gives_an_organization_a_product_and_a_relation() -> None:
    result = RuleExtractor().extract("Initech supplies bearings and seals.", "Vendors in scope")
    assert {(e.label, e.name) for e in result.entities} >= {("Organization", "Initech"), ("Product", "bearings")}
    assert any(r.type == "SUPPLIES" for r in result.relations)


def test_a_list_is_a_set_of_risks_only_in_a_risk_register() -> None:
    items = "- Orion supplies sensors\n- Initech supplies bearings"
    assert not [
        e for e in RuleExtractor().extract(items, "Vendor Risk Review > Vendors in scope").entities if e.label == "Risk"
    ]
    risks = RuleExtractor().extract("- Single-source supply", "Vendor Risk Register > Risks").entities
    assert [e.name for e in risks if e.label == "Risk"] == ["Single-source supply"]


class FakePost:
    def __init__(self, answer: object) -> None:
        self.answer = answer
        self.calls = 0
        self.prompts: list[str] = []

    def __call__(self, _url: str, body: dict[str, object]) -> dict[str, object]:
        self.calls += 1
        self.prompts.append(str(body["prompt"]))
        if isinstance(self.answer, Exception):
            raise self.answer
        return {"response": self.answer if isinstance(self.answer, str) else json.dumps(self.answer)}


def test_the_model_extractor_sends_the_ontology_and_the_checker_removes_what_it_invents() -> None:
    answer = {
        "entities": [
            {"name": "Acme Corp", "label": "Organization", "confidence": 0.9, "sentence": "x"},
            {"name": "Moon", "label": "Planet", "confidence": 0.9},
            {"name": "no label"},
            "junk",
        ],
        "relations": [
            {
                "source": "Acme Corp",
                "source_label": "Organization",
                "type": "INVENTED",
                "target": "Moon",
                "target_label": "Planet",
            },
            {"source": "only a source"},
        ],
    }
    post = FakePost(answer)
    model = OllamaExtractor("http://x/", "m1", post=post)
    raw = model.extract("Acme Corp text", "Doc > Section")
    assert "Classes:" in post.prompts[0]
    assert "Doc > Section" in post.prompts[0]
    assert (model.name, model.prompt_version) == ("ollama:m1", "llm-1")
    kept, dropped = OntologyChecker(ONTOLOGY).check(raw)
    assert [e.name for e in kept.entities] == ["Acme Corp"]
    assert {d.reason for d in dropped} == {"unknown class 'Planet'", "unknown relation 'INVENTED'"}


@pytest.mark.parametrize("answer", ["not json", ["a list"], urllib.error.URLError("down"), TimeoutError()])
def test_the_model_extractor_fails_loudly_and_the_service_skips_only_that_chunk(answer: object) -> None:
    model = OllamaExtractor("http://x", "m1", post=FakePost(answer))
    with pytest.raises(ExtractionError):
        model.extract("text", "Doc")


# ---- cache ----------------------------------------------------------------------------------------------------


def test_the_cache_key_changes_with_the_text_the_extractor_and_the_prompt_version() -> None:
    base = cache_key("m", "v1", "text", "ctx")
    assert base == cache_key("m", "v1", "text", "ctx")
    assert (
        len(
            {
                base,
                cache_key("m", "v2", "text", "ctx"),
                cache_key("n", "v1", "text", "ctx"),
                cache_key("m", "v1", "other", "ctx"),
            }
        )
        == 4
    )


@pytest.mark.parametrize("kind", ["memory", "file"])
def test_a_cached_extractor_calls_the_model_once_and_never_caches_a_failure(kind: str, tmp_path: Path) -> None:
    cache = MemoryExtractionCache() if kind == "memory" else FileExtractionCache(tmp_path / "c")
    good = FakePost(
        {
            "entities": [{"name": "Acme Corp", "label": "Organization", "confidence": 0.9, "sentence": "x"}],
            "relations": [],
        }
    )
    cached = CachedExtractor(OllamaExtractor("http://x", "m", post=good), cache)
    first = cached.extract("same text", "ctx")
    second = cached.extract("same text", "ctx")
    assert first == second
    assert good.calls == 1
    assert (cached.hits, cached.misses) == (1, 1)
    failing = CachedExtractor(OllamaExtractor("http://x", "m", post=FakePost("nope")), cache)
    with pytest.raises(ExtractionError):
        failing.extract("other text", "ctx")
    with pytest.raises(ExtractionError):
        failing.extract("other text", "ctx")  # still not cached


def test_a_damaged_cache_file_is_a_miss(tmp_path: Path) -> None:
    cache = FileExtractionCache(tmp_path)
    assert cache.get("missing") is None
    (tmp_path / "bad.json").write_text("{not json")
    assert cache.get("bad") is None
    (tmp_path / "odd.json").write_text('{"entities": [{"name": "x"}], "relations": []}')
    assert cache.get("odd") is None


def test_the_extractor_choice_follows_the_setting(tmp_path: Path) -> None:
    assert isinstance(extractor_for(Settings()), RuleExtractor)
    chosen = extractor_for(Settings(extract_model="llama3", state_dir=tmp_path))
    assert chosen.name == "ollama:llama3"


# ---- names and resolution -------------------------------------------------------------------------------------


def test_cleaning_matches_dotted_and_spaced_names_and_suffix_families_are_comparable() -> None:
    assert clean_name("A.B.C. Ltd") == clean_name("ABC  Ltd.") == "abc ltd"
    assert clean_name("Café & Co") == "cafe and co"
    assert split_suffix("abc limited") == ("abc", "ltd")
    assert split_suffix("acme") == ("acme", "")
    assert similarity("globex", "globex") == 1.0
    assert similarity("", "") == 0.0


def _mention(
    i: int, name: str, label: str = "Organization", ids: tuple[tuple[str, str], ...] = (), chunk: str = "c1"
) -> Mention:
    return Mention(f"m{i}", chunk, "d1", name, label, 0.9, "s", "run", "rules", ids=ids)


def test_the_five_layers_merge_by_name_by_id_by_judge_and_queue_the_unsure_ones() -> None:
    mentions = [
        _mention(1, "A.B.C. Ltd"),
        _mention(2, "ABC Ltd"),  # layer 1: same after cleaning
        _mention(3, "ABC Limited", ids=(("tax_id", "GB1"),)),
        _mention(4, "ABC Ltd", ids=(("tax_id", "GB1"),)),  # layer 2: same tax id
        _mention(5, "Globex Inc", chunk="c2"),
        _mention(6, "Globex Incorporated", chunk="c2"),  # layer 4: judge says same
        _mention(7, "Delta GmbH", chunk="c3"),
        _mention(8, "Delta Logistics GmbH", chunk="c3"),  # layer 5: unsure, goes to review
        _mention(9, "Acme Corp"),
        _mention(10, "Priya Nair", "Person"),
    ]
    entities, same_as, review = LayeredResolver(default_resolution_layers()).resolve(mentions, [])
    by_id = {e.id: e for e in entities}
    abc = by_id["organization:abc-ltd"]
    assert abc.aliases == ("A.B.C. Ltd", "ABC Limited")
    assert abc.mention_count == 4
    assert not abc.merged_into
    assert by_id["organization:abc-limited"].merged_into == "organization:abc-ltd"
    assert {s.layer for s in same_as} == {2, 4}
    assert [(r.a_id, r.b_id) for r in review] == [("organization:delta-gmbh", "organization:delta-logistics-gmbh")]
    assert not by_id["organization:delta-gmbh"].merged_into
    assert by_id["organization:acme-corp"].aliases == ()
    # the same input always gives the same output
    assert LayeredResolver(default_resolution_layers()).resolve(mentions, []) == (entities, same_as, review)


def test_a_person_wins_over_every_layer_and_two_ids_of_one_kind_never_merge() -> None:
    mentions = [
        _mention(1, "Delta GmbH", chunk="c3"),
        _mention(2, "Delta Logistics GmbH", chunk="c3"),
        _mention(3, "Globex Inc", ids=(("tax_id", "US1"),), chunk="c2"),
        _mention(4, "Globex Incorporated", ids=(("tax_id", "US2"),), chunk="c2"),
    ]
    layers = default_resolution_layers()
    same = [Decision("organization:delta-gmbh", "organization:delta-logistics-gmbh", "same")]
    entities, links, review = LayeredResolver(layers).resolve(mentions, same)
    assert [(s.layer, s.decided_by) for s in links] == [(0, "human")]
    assert not review
    assert {e.id: e.merged_into for e in entities}["organization:delta-gmbh"] == "organization:delta-logistics-gmbh"
    # conflicting ids: the judge says different, so there is nothing to merge and nothing to ask
    assert not [s for s in links if "globex" in s.source_id]
    assert not review
    different = [Decision("organization:globex-inc", "organization:globex-incorporated", "different")]
    _, links, _ = LayeredResolver(layers).resolve(mentions[2:], different)
    assert links == []


def test_the_judge_answers_same_different_or_unsure() -> None:
    from kg_poc.docint.graph.model import Entity

    def entity(name: str, ids: tuple[tuple[str, str], ...] = ()) -> Entity:
        return Entity(name, name, "Organization", (), 0.9, 1, ids=ids)

    judge = RuleJudge()
    assert judge.judge(entity("a"), entity("b"), Candidate("a", "b", 0.95, "r")).answer == "same"
    assert (
        judge.judge(
            entity("a", (("tax_id", "1"),)), entity("b", (("tax_id", "2"),)), Candidate("a", "b", 0.95, "r")
        ).answer
        == "different"
    )
    assert judge.judge(entity("a"), entity("b"), Candidate("a", "b", 0.85, "r")).answer == "unsure"
    assert judge.judge(
        entity("a"), entity("b"), Candidate("a", "b", 0.5, "one name contains the other")
    ).reason.startswith("one name")


# ---- references -----------------------------------------------------------------------------------------------


def _docs() -> list[DocumentRecord]:
    def doc(key: str, version: str, title: str, start: str, end: str | None) -> DocumentRecord:
        return DocumentRecord(f"{key}@{version}", key, title, "p", "markdown", version, "h", "x", start, end)

    return [
        doc("POLICY", "1", "Procurement Policy", "2026-01-01", "2026-03-31"),
        doc("POLICY", "2", "Procurement Policy", "2026-04-01", None),
        doc("CONTRACT", "1", "Supply Contract", "2026-02-01", None),
        doc("CONTRACT", "2", "Supply Contract", "2026-08-01", None),
    ]


def _sec(doc: str, n: int, title: str) -> Section:
    return Section(f"{doc}:s{n}", doc, title, 2, 1, n)


def _chunk(doc: str, section: str, text: str, hidden: bool = False) -> Chunk:
    return Chunk(f"{doc}:c{section}", doc, f"{doc}:s{section}", text, "ctx", 1, None, 1, hidden=hidden)


def test_references_resolve_by_date_stay_in_the_document_and_unknown_ones_are_reported() -> None:
    sections = [
        _sec("POLICY@1", 1, "4.2 Approval limits"),
        _sec("POLICY@2", 1, "4.2 Approval limits"),
        _sec("POLICY@2", 2, "Annex B. Approved vendors"),
        _sec("CONTRACT@1", 1, "1. Scope"),
        _sec("CONTRACT@1", 2, "3. Notice"),
        _sec("CONTRACT@2", 1, "1. Scope"),
        _sec("CONTRACT@2", 2, "3. Notice"),
    ]
    chunks = [
        _chunk("CONTRACT@1", "1", "Needs approval as per Policy 4.2. See Annex B and Annex Z. Clause 3 applies."),
        _chunk("CONTRACT@2", "1", "Approval as per Policy 4.2."),
        _chunk("CONTRACT@2", "2", "Hidden note about Policy 4.2", hidden=True),
        _chunk("POLICY@2", "2", "Annex B repeats Policy 9."),
    ]
    links, unresolved = RegexReferenceLinker().link(chunks, sections, _docs())
    got = {(link.chunk_id, link.text): link.section_id for link in links}
    assert got[("CONTRACT@1:c1", "Policy 4.2")] == "POLICY@1:s1"  # the version valid on 2026-02-01
    assert got[("CONTRACT@2:c1", "Policy 4.2")] == "POLICY@2:s1"
    assert got[("CONTRACT@1:c1", "Annex B")] == "POLICY@2:s2"  # only one annex B exists
    assert got[("CONTRACT@1:c1", "Clause 3")] == "CONTRACT@1:s2"  # clauses stay inside their document
    assert not any(c == "CONTRACT@2:c2" for c, _ in got)  # hidden text is not linked
    assert ("POLICY@2:c2", "Annex B") not in got  # a section does not refer to itself
    assert any("Annex Z" in u for u in unresolved)
    assert any("Policy 9" in u for u in unresolved)


# ---- service and command line ---------------------------------------------------------------------------------


@pytest.fixture
def graph_app() -> App:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    assert app.docint is not None
    app.docint.store.write(sample_build())
    return app


def test_build_is_repeatable_decisions_stick_and_undo_keeps_both_entities(graph_app: App) -> None:
    assert graph_app.docint is not None
    svc = graph_app.docint.graph.service
    first = svc.build()
    assert svc.build().counts() == first.counts()
    assert first.run_id.startswith("graph-")
    assert first.counts()["Review"] == 1
    assert first.counts()["SAME_AS"] == 3  # ABC by tax id; Globex joins "Globex Inc" and "Globex Incorporated"
    assert any("Annex A" in u for u in first.unresolved)
    pair = first.review[0]
    decided = svc.decide(pair.a_id, pair.b_id, "same")
    assert decided.counts()["Review"] == 0
    assert decided.counts()["SAME_AS"] == 4
    assert svc.build().counts()["SAME_AS"] == 4  # the answer survives a rebuild
    link = next(s for s in decided.same_as if s.layer == 0)
    undone = svc.undo(link.id)
    assert undone.counts()["Entity"] == first.counts()["Entity"]
    assert undone.counts()["SAME_AS"] == 3
    assert [s.status for s in undone.same_as].count("undone") == 1
    assert svc.build().counts()["Review"] == 0  # "different" is remembered, so it is not asked again
    for args in (("x", "y", "same"), (pair.a_id, pair.a_id, "same"), (pair.a_id, pair.b_id, "maybe")):
        with pytest.raises(ValueError, match=r"no entity|two different|must be"):
            svc.decide(*args)
    with pytest.raises(ValueError, match="no active SAME_AS"):
        svc.undo("nothing")


def test_an_empty_corpus_and_a_failing_model_are_reported_not_hidden() -> None:
    app = build_app(Settings(backend="memory", passage_store="memory-keyword", read_guard="direct"))
    assert app.docint is not None
    with pytest.raises(ValueError, match="corpus is empty"):
        app.docint.graph.service.build()
    from kg_poc.docint.graph.resolution.layers import LayeredResolver as Resolver
    from kg_poc.wiring.docint_graph import build_graph_service

    app.docint.store.write(sample_build())
    broken = OllamaExtractor("http://x", "m", post=FakePost("nope"))
    service = build_graph_service(
        app.docint.store,
        app.docint.graph.reader,
        app.docint.graph.writer,
        extractor=broken,
        checker=OntologyChecker(ONTOLOGY),
        resolver=Resolver(default_resolution_layers()),
        linker=RegexReferenceLinker(),
    )
    build = service.build()
    assert build.counts()["Mention"] == 0
    assert build.dropped
    assert "extractor failed" in build.dropped[0].reason


def test_hidden_comments_never_become_mentions(graph_app: App) -> None:
    assert graph_app.docint is not None
    build = graph_app.docint.graph.service.build()
    hidden = {c.id for d in graph_app.docint.store.documents() for c in graph_app.docint.store.chunks(d.id) if c.hidden}
    assert hidden
    assert not hidden & {m.chunk_id for m in build.mentions}


def test_the_graph_commands_walk_the_whole_flow(graph_app: App, capsys: pytest.CaptureFixture[str]) -> None:
    def run(*words: str) -> tuple[int, str]:
        capsys.readouterr()
        code = _run(_parser().parse_args(["docs", "graph", *words]), graph_app)
        return code, capsys.readouterr().out

    code, out = run("build")
    assert code == 0
    assert "waiting for review 1" in out
    assert "integrity: ok (4 rules)" in out
    assert "same: ABC Limited = ABC Ltd (layer 2" in out
    assert "unresolved reference" in out
    assert "Organization 5" in run("show")[1] or "organization:abc-ltd" in run("show")[1]
    detail = run("show", "--name", "ABC Limited")[1]
    assert "also written as: A.B.C. Ltd, ABC Limited" in detail
    assert "-[PARTY_TO]->" in detail
    assert "Delta GmbH" in run("review")[1]
    pair = "organization:delta-gmbh~organization:delta-logistics-gmbh"
    assert "layer 0, human decision" in run("decide", pair, "same")[1]
    undo = "sameas:organization:delta-gmbh>organization:delta-logistics-gmbh"
    assert "layer 0" not in run("undo", undo)[1]
    assert run("check") == (0, "graph integrity: ok\n")
    assert run("prune") == (0, "removed 0 items that lost their evidence\n")
    with pytest.raises(ValueError, match="no entity named 'zzz'"):
        run("show", "--name", "zzz")
    with pytest.raises(ValueError, match="joined by"):
        run("decide", "justone", "same")


def test_check_reports_problems_and_a_merged_name_shows_its_canonical_entity(
    graph_app: App, capsys: pytest.CaptureFixture[str]
) -> None:
    assert graph_app.docint is not None
    graph = graph_app.docint.graph
    graph.service.build()
    args = _parser().parse_args(["docs", "graph", "show", "--name", "Globex Incorporated"])
    assert _docs_graph(args, graph) == 0
    assert capsys.readouterr().out.startswith("Globex Inc  [Organization]")
    docs = graph_app.docint.store
    docs.write(sample_build().__class__(documents=sample_build().documents[:1]))
    assert _docs_graph(_parser().parse_args(["docs", "graph", "check"]), graph) == 1
    assert "points at missing chunk" in capsys.readouterr().out


def test_the_sample_vendor_file_exists_for_the_resolution_demo() -> None:
    text = (CORPUS / "vendor-master-data.md").read_text()
    assert "GB123456789" in text
    assert "Delta Logistics GmbH" in text


def test_the_marked_sample_gives_precision_and_recall_per_class_and_catches_a_worse_extractor(
    graph_app: App, capsys: pytest.CaptureFixture[str]
) -> None:
    assert graph_app.docint is not None
    build = graph_app.docint.graph.service.build()
    gold, floor = load_gold(CORPUS.parent / "gold" / "entities.json")
    result = evaluate(build, gold, floor)
    by_class = {s.label: s for s in result.scores}
    assert result.passed
    assert by_class["Organization"].precision == 1.0
    assert by_class["Organization"].recall == 1.0  # "the Globex contract" is found through the vocabulary file
    assert not any("Globex" in m for m in result.missed)
    # a change that loses a whole class is caught
    kept = replace(build, mentions=tuple(m for m in build.mentions if m.label != "Product"))
    worse = evaluate(kept, gold, floor)
    assert not worse.passed
    assert {s.label for s in worse.scores if s.recall < floor} == {"Product"}
    # a wrong item that gets extracted lowers precision
    extra = [*gold, GoldItem("ACME-SUPPLY@2", "Organization", "Acme Corp", right=False)]
    lowered = {s.label: s for s in evaluate(build, extra, floor).scores}
    assert lowered["Organization"].precision < 1.0
    text = render_evaluation(worse)
    assert "BELOW FLOOR" in text
    assert "evaluation: below the floor" in text
    _run(_parser().parse_args(["docs", "graph", "eval"]), graph_app)
    assert "evaluation: ok" in capsys.readouterr().out
