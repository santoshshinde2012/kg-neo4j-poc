"""Wiring for document question answering: router, handlers, policy and observers."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from kg_poc.adapters.docint.hhem_judge import HhemJudge
from kg_poc.adapters.docint.ollama_answers import OllamaGeneral, OllamaWriter
from kg_poc.adapters.docint.ollama_judge import OllamaJudge
from kg_poc.config import Settings
from kg_poc.docint.access import AccessGuard
from kg_poc.docint.ports import DocStore
from kg_poc.docint.qa.ambiguity import DocumentAmbiguity
from kg_poc.docint.qa.conflicts import VersionConflicts
from kg_poc.docint.qa.cypher import CountingHandler, RuleCypherPlanner
from kg_poc.docint.qa.faithfulness import FaithfulnessJudge, LexicalJudge
from kg_poc.docint.qa.focus import TitleFocus
from kg_poc.docint.qa.general import NoGeneral
from kg_poc.docint.qa.handlers import BigPictureHandler, LinkedHandler, SheetHandler, SimpleFactHandler
from kg_poc.docint.qa.policy import LadderPolicy
from kg_poc.docint.qa.ports import (
    AnswerObserver,
    AnswerWriter,
    CommunityLookup,
    CypherRunner,
    GeneralKnowledge,
    PathHandler,
    QuestionRouter,
)
from kg_poc.docint.qa.rewriter import RuleRewriter
from kg_poc.docint.qa.router import FixedRouter, RuleRouter
from kg_poc.docint.qa.service import DocQuestionAnswerer
from kg_poc.docint.qa.statistics import CorpusStatistics
from kg_poc.docint.qa.writer import ClaimChecker, ExtractiveWriter
from kg_poc.wiring.docint_graph import GraphServices
from kg_poc.wiring.docint_search import SearchServices


@dataclass
class QaServices:
    """Questions over the stored corpus: the answerer and what its router can reach."""

    answerer: DocQuestionAnswerer
    docs: DocStore
    judge: FaithfulnessJudge  # judges each claim against its cited evidence in `docs ask-eval`
    baselines: Mapping[str, DocQuestionAnswerer] = field(default_factory=dict)  # `docs answer-baseline`


# Judges chosen by name in KG_JUDGE_MODEL. Any other name is an Ollama model; none is the lexical judge.
NAMED_JUDGES: dict[str, Callable[[Settings], FaithfulnessJudge]] = {
    "hhem": lambda _settings: HhemJudge(),
}


def judge_for(settings: Settings) -> FaithfulnessJudge:
    """Choose the faithfulness judge: lexical by default, a named judge such as ``hhem``, otherwise an Ollama model."""
    if not settings.judge_model:
        return LexicalJudge()
    named = NAMED_JUDGES.get(settings.judge_model.lower())
    if named is not None:
        return named(settings)
    return OllamaJudge(settings.judge_model, settings.ollama_url)


def build_qa_services(
    settings: Settings,
    docs: DocStore,
    graph: GraphServices,
    search: SearchServices,
    *,
    access: AccessGuard,
    runner: CypherRunner | None,
    communities: CommunityLookup | None = None,
    observer: AnswerObserver | None = None,
) -> QaServices:
    """Every step of an answer is chosen here: router, one handler per path, writer, checker, policy."""
    writer: AnswerWriter = (
        OllamaWriter(settings.answer_model, settings.ollama_url) if settings.answer_model else ExtractiveWriter()
    )
    general: GeneralKnowledge = (
        OllamaGeneral(settings.answer_model, settings.ollama_url) if settings.answer_model else NoGeneral()
    )
    handlers: tuple[PathHandler, ...] = (
        SimpleFactHandler(docs, search.service),
        LinkedHandler(docs, search.service, graph.reader),
        CountingHandler(docs, RuleCypherPlanner(graph.reader), runner),
        SheetHandler(docs),
        BigPictureHandler(communities),
    )

    def answerer_with(
        router: QuestionRouter, paths: tuple[PathHandler, ...], watching: AnswerObserver | None
    ) -> DocQuestionAnswerer:
        return DocQuestionAnswerer(
            access=access,
            router=router,
            handlers=paths,
            writer=writer,
            checker=ClaimChecker(),
            policy=LadderPolicy(),
            conflicts=VersionConflicts(),
            ambiguity=DocumentAmbiguity(),
            statistics=CorpusStatistics(docs),
            focus=TitleFocus(),
            rewriter=RuleRewriter(),
            general=general,
            observer=watching,
        )

    answerer = answerer_with(RuleRouter(), handlers, observer)
    plain = FixedRouter("simple_fact", "baseline: plain search, graph off")
    baselines = {  # the baselines are not audited: they are measurements, not answers anyone reads
        "vector only": answerer_with(plain, (SimpleFactHandler(docs, search.service, "vector"),), None),
        "hybrid search": answerer_with(plain, (SimpleFactHandler(docs, search.service, "hybrid"),), None),
        "graph and search": answerer,
    }
    judge = judge_for(settings)
    return QaServices(answerer, docs, judge, baselines)
