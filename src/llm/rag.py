"""
Capability 2 - RAG over support tickets + customer feedback.

Embeddings: TF-IDF (word 1-2 grams) + cosine similarity by default - fully local, zero downloads.
Optional: set RAG_BACKEND=chroma to use ChromaDB (requires `pip install chromadb`; its default
embedding model downloads on first use).  The interface is identical, so swapping embeddings/vector
store is a one-line change.

Answers are grounded: the LLM only sees retrieved records, and the response states how many records
it is based on.
"""
from __future__ import annotations
import os, re
from dataclasses import dataclass
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from src.database import db
from src.llm.llm_client import LLMClient, LLMError

TOPIC_KEYWORDS = {   # cheap query->category hint so e.g. 'payment failures' also filters sensibly
    "payment": "Billing & Payments", "billing": "Billing & Payments", "charge": "Billing & Payments", "refund": "Billing & Payments",
    "login": "Account Access", "password": "Account Access", "buffer": "Streaming Quality", "quality": "Streaming Quality",
    "stream": "Streaming Quality", "app": "Device & App", "device": "Device & App", "cancel": "Subscription", "renew": "Subscription",
    "content": "Content", "catalog": "Content",
}


@dataclass
class Corpus:
    docs: pd.DataFrame            # doc_id, source, customer_id, date, category, rating, text


def load_corpus() -> Corpus:
    t = db.read_df("SELECT ticket_id AS doc_id, customer_id, ticket_date AS date, issue_category AS category, issue_subcategory AS subcategory, "
                   "customer_satisfaction_score AS rating, ticket_description AS text FROM support_tickets WHERE ticket_description IS NOT NULL")
    t["source"] = "ticket"
    f = db.read_df("SELECT feedback_id AS doc_id, customer_id, feedback_date AS date, sentiment_validated AS category, '' AS subcategory, "
                   "rating, feedback_text AS text FROM customer_feedback WHERE feedback_text IS NOT NULL")
    f["source"] = "feedback"
    return Corpus(pd.concat([t, f], ignore_index=True))


class Retriever:
    def __init__(self, corpus: Corpus | None = None, backend: str | None = None):
        self.corpus = corpus or load_corpus()
        self.docs = self.corpus.docs.reset_index(drop=True)
        self.backend = (backend or os.getenv("RAG_BACKEND", "tfidf")).lower()
        if self.backend == "chroma":
            import chromadb
            self._client = chromadb.Client()
            self._col = self._client.create_collection("cx_text")
            for i in range(0, len(self.docs), 2000):
                chunk = self.docs.iloc[i:i + 2000]
                self._col.add(ids=chunk.doc_id.tolist(), documents=chunk.text.tolist(),
                              metadatas=[{"source": s} for s in chunk.source])
        else:
            self._vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, stop_words="english")
            self._X = self._vec.fit_transform(self.docs.text)

    def search(self, query: str, k: int = 25, source: str | None = None) -> pd.DataFrame:
        if self.backend == "chroma":
            res = self._col.query(query_texts=[query], n_results=k, where={"source": source} if source else None)
            ids = res["ids"][0]; sc = [1 - d for d in res["distances"][0]]
            out = self.docs.set_index("doc_id").loc[ids].reset_index(); out["score"] = sc
            return out
        q = self._vec.transform([query])
        sims = (self._X @ q.T).toarray().ravel()
        if source: sims = np.where(self.docs.source == source, sims, -1)
        idx = np.argsort(-sims)[:k]
        out = self.docs.iloc[idx].copy(); out["score"] = sims[idx]
        return out[out.score > 0.02]


RAG_SYSTEM = """You are a customer-insights analyst. Summarise what customers are saying, using ONLY the records provided.
Structure: (1) 2-3 sentence summary, (2) top themes with how many of the records support each, (3) one suggested action.
State the number of records your summary is based on. Do not invent statistics beyond the counts given in the context."""


def answer(question: str, retriever: Retriever, client: LLMClient | None = None, k: int = 25, source: str | None = None) -> dict:
    client = client or LLMClient()
    hits = retriever.search(question, k=k, source=source)
    if hits.empty:
        return dict(answer="No relevant support tickets or feedback were found for that question.", n_records=0, records=hits, mode="none")
    # grounded facts computed from the retrieved records (these are the only numbers the LLM may use)
    facts = {"n_records": len(hits), "by_source": hits.source.value_counts().to_dict(),
             "by_category": hits.category.value_counts().head(5).to_dict(),
             "by_subcategory": hits[hits.subcategory.astype(str) != ""].subcategory.value_counts().head(5).to_dict(),
             "avg_rating": round(float(hits.rating.dropna().mean()), 2) if hits.rating.notna().any() else None}
    ctx = "\n".join(f"[{r.doc_id}] ({r.source}, {r.category}, rating={r.rating}) {r.text}" for r in hits.head(20).itertuples())
    if client.is_live:
        try:
            txt = client.complete(RAG_SYSTEM, f"Question: {question}\n\nCounts: {facts}\n\nRecords:\n{ctx}", max_tokens=600)
            return dict(answer=txt, n_records=len(hits), records=hits, facts=facts, mode="llm")
        except LLMError:
            pass
    # offline extractive summary
    lines = [f"Based on **{facts['n_records']}** retrieved records ({', '.join(f'{v} {k}s' for k, v in facts['by_source'].items())}):"]
    if facts["by_subcategory"]:
        lines.append("Most common issue types: " + ", ".join(f"{k} ({v})" for k, v in facts["by_subcategory"].items()) + ".")
    elif facts["by_category"]:
        lines.append("Most common labels: " + ", ".join(f"{k} ({v})" for k, v in facts["by_category"].items()) + ".")
    if facts["avg_rating"] is not None: lines.append(f"Average rating/CSAT across these records: {facts['avg_rating']}.")
    lines.append("Representative comments:")
    for r in hits.head(3).itertuples(): lines.append(f"- “{r.text}” ({r.doc_id})")
    return dict(answer="\n".join(lines), n_records=len(hits), records=hits, facts=facts, mode="offline-extractive")
