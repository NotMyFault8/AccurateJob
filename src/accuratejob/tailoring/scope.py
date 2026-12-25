"""Where one piece of writing may be sent. Decided before its prompt is built, and it only ever narrows:
your chosen cloud service → a model on this computer → your own text. One Writing for each answer or letter, so two jobs never share a state."""
from __future__ import annotations

import re
from typing import Any


def _says(word: str, text: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text))


class Writing:
    def __init__(self, llm, task: str, private: list[str] | None = None, only_here: bool = False):
        """private: words such as your name. A remark that repeats one doesn't leave unless the text it is about has it too.
        only_here: this text must not leave, whatever the settings allow."""
        self.llm, self.task, self.private = llm, task, [w.casefold() for w in private or [] if w.strip()]
        goes_to = getattr(llm, "goes_to", None)
        self.initial_backend = self.effective_backend = str(goes_to(task)) if goes_to else "local"
        self.cloud = self.initial_backend == "cloud"
        self.fallback_reason = ""
        if only_here and self.cloud:
            self.cloud, self.effective_backend, self.fallback_reason = False, "local", "private_text"

    @property
    def allowed_destinations(self) -> list[str]:
        return ["cloud", "local"] if self.cloud else ["local"]

    def complete(self, system: str, prompt: str, **options) -> tuple[str | None, str]:
        """Like LLMRouter.complete. Once the cloud has failed, nothing of this piece goes there again: from then on the draft is
        the local model's, and the remarks on it quote your materials."""
        was_cloud = self.cloud
        if self.initial_backend == "cloud" and not was_cloud:
            options["local_only"] = True
        text, model = self.llm.complete(self.task, system, prompt, **options)
        if was_cloud and not self.llm.from_cloud(model):
            self.cloud, self.effective_backend, self.fallback_reason = False, "local", "cloud_unavailable"
        return text, model

    def remarks(self, problems: list[str], *sent: str) -> list[str]:
        """What the checks found, for the next attempt. The cloud gets the kind of problem; the quoted part only when it was in what it wrote or in the posting,
        because the checks also quote your other materials."""
        if not self.cloud:
            return problems
        known = " ".join(" ".join(sent).casefold().split())
        out = []
        for p in problems:
            kind, colon, quote = p.partition(": ")
            p = p if not colon or " ".join(quote.casefold().split()) in known else kind
            if not any(_says(w, p.casefold()) and not _says(w, known) for w in self.private):
                out.append(p)
        return list(dict.fromkeys(out))

    def record(self) -> dict[str, Any]:
        return {"initial_backend": self.initial_backend, "effective_backend": self.effective_backend,
                "allowed_destinations": self.allowed_destinations, "fallback_reason": self.fallback_reason}
