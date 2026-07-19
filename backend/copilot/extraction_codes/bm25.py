from rank_bm25 import BM25Okapi
import re
import pickle
from pathlib import Path


class BM25Retriever:

    def __init__(self, index_path="./storage/bm25"):

        self.index_path = Path(index_path)
        self.index_path.mkdir(parents=True, exist_ok=True)

        self.documents = []
        self.tokenized_docs = []
        self.bm25 = None

    # -----------------------------
    # Tokenizer
    # -----------------------------
    def tokenize(self, text):

        text = text.lower()

        tokens = re.findall(r"[a-zA-Z0-9_-]+", text)

        return tokens

    # -----------------------------
    # Build Index
    # -----------------------------
    def build(self, documents):

        self.documents = documents

        self.tokenized_docs = [
            self.tokenize(doc["chunk"])
            for doc in documents
        ]

        self.bm25 = BM25Okapi(self.tokenized_docs)

        self.save()

        print(f"BM25 indexed {len(documents)} chunks.")

    # -----------------------------
    # Search
    # -----------------------------
    def search(self, query, top_k=5):

        query_tokens = self.tokenize(query)

        scores = self.bm25.get_scores(query_tokens)

        ranked = sorted(
            enumerate(scores),
            key=lambda x: x[1],
            reverse=True
        )

        results = []

        for idx, score in ranked[:top_k]:

            results.append({
                "score": float(score),
                "payload": self.documents[idx]
            })

        return results

    # -----------------------------
    # Save
    # -----------------------------
    def save(self):

        with open(self.index_path / "bm25.pkl", "wb") as f:

            pickle.dump(
                {
                    "documents": self.documents,
                    "tokenized_docs": self.tokenized_docs,
                    "bm25": self.bm25
                },
                f
            )

    # -----------------------------
    # Load
    # -----------------------------
    def load(self):

        with open(self.index_path / "bm25.pkl", "rb") as f:

            data = pickle.load(f)

        self.documents = data["documents"]
        self.tokenized_docs = data["tokenized_docs"]
        self.bm25 = data["bm25"]

        print("BM25 index loaded.")