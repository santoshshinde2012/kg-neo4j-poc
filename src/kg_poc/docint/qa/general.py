"""General knowledge, labeled as such. Off by default: with nothing configured, no answer stays no answer."""

from __future__ import annotations

from kg_poc.docint.ollama_http import Post, http_post


class NoGeneral:
    """General knowledge source that is switched off and never answers."""

    def answer(self, question: str) -> str | None:  # noqa: ARG002
        """Answer from general knowledge, or return None when this source is off."""
        return None


class OllamaGeneral:
    """General knowledge source backed by a local model served by Ollama."""

    def __init__(self, model: str, url: str, post: Post = http_post) -> None:
        """Create the Ollama general."""
        self._model, self._url, self._post = model, url, post

    def answer(self, question: str) -> str | None:
        """Answer from general knowledge, or return None when this source is off."""
        prompt = f"Answer in two sentences from general knowledge. If you are not sure, say nothing.\n\n{question}"
        reply = self._post(f"{self._url}/api/generate", {"model": self._model, "prompt": prompt, "stream": False})
        text = str(reply.get("response", "")).strip()
        return text or None
