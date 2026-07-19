from sentence_transformers import CrossEncoder

class Reranker:
    """
    Reranker using a Cross-Encoder model.
    It takes a query and a list of results (from RRF/BM25/Qdrant)
    and rescores them using a more accurate cross-attention mechanism.
    """
    def __init__(self, model_name="BAAI/bge-reranker-base"):
        print(f"Loading Reranker Model: {model_name}...")
        self.model = CrossEncoder(model_name)

    def rerank(self, query, results, top_k=5):
        """
        Reranks the results based on the query.
        
        results: List of dicts, where each dict has a 'payload' containing 'chunk'.
        """
        if not results:
            return []
            
        # Prepare input pairs: [query, document_text]
        pairs = [[query, res["payload"]["chunk"]] for res in results]
        
        # Predict scores
        scores = self.model.predict(pairs)
        
        # Assign scores and sort
        for i, res in enumerate(results):
            # Keep the original score if needed, but we sort by rerank_score
            res["original_score"] = res.get("score", 0.0)
            res["score"] = float(scores[i])  # Update score with reranker score
            
        ranked_results = sorted(results, key=lambda x: x["score"], reverse=True)
        
        return ranked_results[:top_k]
