"""A faithfulness judge backed by Vectara's HHEM-2.1-Open classifier, run locally, with the lexical judge as fallback.

HHEM-2.1-Open (a fine-tuned T5 cross-encoder, about 440 MB) scores how far a premise supports a hypothesis, from 0
to 1. It runs on a CPU in well under a second per claim and needs no generative model. It is loaded lazily on the
first claim from the ``models`` dependency group (``uv sync --group models``) at a pinned revision, because the model
runs its own code (``trust_remote_code``). When it cannot be loaded (offline with no cached copy, or the group not
installed) every claim goes to the fallback and the switch is logged once.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence

from kg_poc.docint.qa.faithfulness import FaithfulnessJudge, LexicalJudge

log = logging.getLogger(__name__)

MODEL = "vectara/hallucination_evaluation_model"
REVISION = "de9a5e6ba9ba49531a022dba17e35ffeb2a6fad8"  # pinned: the model runs its own code
THRESHOLD = 0.5  # the model card's cut between consistent and hallucinated

Scorer = Callable[[list[tuple[str, str]]], list[float]]  # (premise, hypothesis) pairs to consistency scores


def load_hhem() -> Scorer:
    """Load HHEM-2.1-Open from the Hugging Face cache, downloading it on first use."""
    from transformers import AutoModelForSequenceClassification  # noqa: PLC0415 - optional, heavy

    model = AutoModelForSequenceClassification.from_pretrained(MODEL, revision=REVISION, trust_remote_code=True)
    model.eval()

    def score(pairs: list[tuple[str, str]]) -> list[float]:
        return [float(x) for x in model.predict(pairs)]

    return score


class HhemJudge:
    """Judges a claim supported when HHEM scores the joined evidence as consistent with it (score >= threshold)."""

    def __init__(
        self,
        loader: Callable[[], Scorer] = load_hhem,
        threshold: float = THRESHOLD,
        fallback: FaithfulnessJudge | None = None,
    ) -> None:
        """Create the judge; the model is not loaded until the first claim."""
        self._loader, self._threshold = loader, threshold
        self._fallback = fallback or LexicalJudge()
        self._scorer: Scorer | None = None
        self._failed = False
        self.fallbacks = 0

    @property
    def name(self) -> str:
        """The judge, shown in the report."""
        return "hhem-2.1-open" if not self._failed else f"hhem-2.1-open (unavailable, {self._fallback.name})"

    def _model(self) -> Scorer | None:
        if self._scorer is None and not self._failed:
            try:
                self._scorer = self._loader()
            except (ImportError, OSError, ValueError, RuntimeError) as exc:
                self._failed = True
                log.warning("HHEM could not be loaded, the lexical judge is used instead: %s", type(exc).__name__)
        return self._scorer

    def score(self, claim: str, evidence: Sequence[str]) -> float | None:
        """Return HHEM's consistency score for the claim against the evidence, or None when the model is unavailable."""
        scorer = self._model()
        if scorer is None:
            return None
        try:
            return scorer([("\n".join(evidence), claim)])[0]
        except (RuntimeError, ValueError, IndexError) as exc:
            log.warning("HHEM failed on a claim, the lexical judge is used instead: %s", type(exc).__name__)
            return None

    def supported(self, claim: str, evidence: Sequence[str]) -> bool:
        """Return whether HHEM judges the claim supported, never with no evidence; the fallback decides offline."""
        if not evidence:
            return False
        value = self.score(claim, evidence)
        if value is None:
            self.fallbacks += 1
            return self._fallback.supported(claim, evidence)
        return value >= self._threshold
