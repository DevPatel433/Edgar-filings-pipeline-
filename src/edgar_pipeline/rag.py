"""Retrieval with citations. Without ANTHROPIC_API_KEY it returns extractive passages only."""
import logging
import os

log = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You answer questions about SEC filings using only the numbered passages provided. "
    "Cite passages inline as [n]. If the passages do not contain the answer, say so."
)


class RagService:
    def __init__(self, store, embedder, top_k: int = 5):
        self.store = store
        self.embedder = embedder
        self.top_k = top_k

    def ask(self, question: str, k: int | None = None) -> dict:
        qvec = self.embedder.embed([question])[0]
        hits = self.store.search(qvec, self.embedder.name, k or self.top_k)
        citations = [
            {"ticker": h["ticker"], "form": h["form"], "filing_date": h["filing_date"],
             "section": h["section"], "chunk_id": h["chunk_id"], "score": round(h["score"], 4)}
            for h in hits
        ]
        answer = self._synthesize(question, hits)
        self._trace(question, answer, citations)
        return {
            "question": question,
            "answer": answer,
            "passages": None if answer else [h["text"] for h in hits],
            "citations": citations,
        }

    def _synthesize(self, question: str, hits: list):
        if not hits or not os.getenv("ANTHROPIC_API_KEY"):
            return None
        import anthropic  # optional dependency

        context = "\n\n".join(f"[{i + 1}] ({h['ticker']} {h['form']} {h['filing_date']}, Item {h['section']})\n{h['text']}"
                              for i, h in enumerate(hits))
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model=os.getenv("LLM_MODEL", "claude-haiku-5-5"),
            max_tokens=600,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": f"Passages:\n{context}\n\nQuestion: {question}"}],
        )
        return "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")

    def _trace(self, question, answer, citations) -> None:
        """Optional Langfuse trace (written against the Langfuse v2 Python SDK)."""
        if not os.getenv("LANGFUSE_PUBLIC_KEY"):
            return
        try:
            from langfuse import Langfuse
            Langfuse().trace(name="ask", input=question,
                             output={"answer": answer, "citations": citations})
        except Exception:  # tracing must never break a request
            log.warning("langfuse trace failed", exc_info=True)
