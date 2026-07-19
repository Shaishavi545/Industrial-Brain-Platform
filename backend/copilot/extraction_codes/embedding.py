# retrieval/embedding.py

from sentence_transformers import SentenceTransformer
from typing import List


class EmbeddingModel:

    def __init__(self):
        self.model = SentenceTransformer("BAAI/bge-small-en-v1.5")
        self.dimension = self.model.get_embedding_dimension()
    def embed(self, text: str) -> List[float]:
        """
        Embed a single string.
        """

        embedding = self.model.encode(
            text,
            normalize_embeddings=True
        )

        return embedding.tolist()

    def embed_documents(self, documents):

        texts = [doc["chunk"] for doc in documents]

        embeddings = self.model.encode(
            texts,
            batch_size=32,
            show_progress_bar=True,
            normalize_embeddings=True
        )

        for doc, emb in zip(documents, embeddings):

            doc["embedding"] = emb.tolist()

        return documents