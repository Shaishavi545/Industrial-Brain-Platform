from collections import defaultdict


class ReciprocalRankFusion:
    """
    Reciprocal Rank Fusion (RRF)

    Combines ranked results from multiple retrieval systems
    (e.g., Qdrant + BM25).

    Reference:
    Cormack et al. (2009)
    k = 60 is the standard value.
    """

    def __init__(self, k: int = 60):
        self.k = k

    def fuse(self, ranked_lists, top_k=10):
        """
        Parameters
        ----------
        ranked_lists : List[List[dict]]

            Example:
            [
                qdrant_results,
                bm25_results
            ]

        Each result should look like:

        {
            "score": ...,
            "payload": {
                "id": "...",
                ...
            }
        }

        Returns
        -------
        List[dict]
            Fused ranking
        """

        fused_scores = defaultdict(float)
        fused_payloads = {}

        for ranked in ranked_lists:

            for rank, item in enumerate(ranked, start=1):

                payload = item["payload"]

                doc_id = payload["id"]

                fused_scores[doc_id] += 1 / (self.k + rank)

                fused_payloads[doc_id] = payload

        ranked = sorted(
            fused_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )

        results = []

        for doc_id, score in ranked[:top_k]:

            results.append({
                "score": score,
                "payload": fused_payloads[doc_id]
            })

        return results