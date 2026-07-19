import json
import sys
import os

from embedding import EmbeddingModel
from vector_store import VectorStore
from bm25 import BM25Retriever
from rrf import ReciprocalRankFusion
from graph_store import GraphStore, MockEntityExtractor


def index():
    print("--- Starting Indexing ---")
    base_dir = os.path.dirname(os.path.abspath(__file__))
    chunks_path = os.path.join(base_dir, "../../chunks.json")
    
    with open(chunks_path, encoding="utf8") as f:
        chunks = json.load(f)

    embedder = EmbeddingModel()
    print("Embedding documents...")
    documents = embedder.embed_documents(chunks)

    vector_db = VectorStore(
        vector_size=embedder.dimension,
        path=os.path.join(base_dir, "../../storage/qdrant")
    )
    vector_db.reset()
    vector_db.upsert(documents)

    bm25 = BM25Retriever(index_path=os.path.join(base_dir, "../../storage/bm25"))
    bm25.build(chunks)
    
    # ---------------------------------------------------------
    # Knowledge Graph Indexing
    # ---------------------------------------------------------
    print("Building Knowledge Graph...")
    graph_store = GraphStore()
    
    for chunk in chunks:
        # 1. Extract entities and relationships using Mock (or LLM)
        nodes, relationships = MockEntityExtractor.extract(chunk["chunk"])
        
        # 2. Create Nodes
        for node in nodes:
            graph_store.create_node(
                label=node["label"],
                name=node["name"],
                source=chunk["source"],
                page=chunk["page"],
                chunk_id=chunk["id"]
            )
            
        # 3. Create Relationships
        for rel in relationships:
            graph_store.create_relationship(
                from_label=rel["from_label"],
                from_name=rel["from"],
                rel_type=rel["rel"],
                to_label=rel["to_label"],
                to_name=rel["to"],
                source=chunk["source"],
                page=chunk["page"],
                chunk_id=chunk["id"]
            )
            
    print("--- Indexing Complete ---")


def query_search(query_text):
    print(f"--- Starting Query: {query_text} ---")
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    embedder = EmbeddingModel()
    
    vector_db = VectorStore(
        vector_size=embedder.dimension,
        path=os.path.join(base_dir, "../../storage/qdrant")
    )
    
    query_vector = embedder.embed(query_text)
    
    vector_results = vector_db.search(
        query_vector,
        limit=10
    )

    bm25 = BM25Retriever(index_path=os.path.join(base_dir, "../../storage/bm25"))
    bm25.load()
    
    bm25_results = bm25.search(
        query_text,
        top_k=10
    )

    rrf = ReciprocalRankFusion()
    
    # We fetch a larger top_k from RRF (e.g., 20) to give the reranker more context
    fused_results = rrf.fuse(
        [
            vector_results,
            bm25_results
        ],
        top_k=20
    )

    from reranker import Reranker
    reranker_model = Reranker()
    results = reranker_model.rerank(query_text, fused_results, top_k=10)

    # ---------------------------------------------------------
    # Knowledge Graph Retrieval
    # ---------------------------------------------------------
    graph_store = GraphStore()
    
    # Mocking "Extract equipment names from user query"
    extracted_equipment = []
    if "compressor" in query_text.lower():
        extracted_equipment.append("Compressor")
        
    graph_context = {
        "equipment": extracted_equipment,
        "sensors": [],
        "failures": [],
        "procedures": [],
        "connections": []
    }
    
    for eq in extracted_equipment:
        graph_context["sensors"].extend(graph_store.get_sensors_for_equipment(eq))
        graph_context["failures"].extend(graph_store.get_failures_for_equipment(eq))
        graph_context["procedures"].extend(graph_store.get_procedures_for_equipment(eq))
        
    graph_context["connections"] = graph_store.get_connected_equipment()

    print("=" * 80)
    print("--- GRAPH CONTEXT (Neo4j) ---")
    print(json.dumps(graph_context, indent=2))
    print("=" * 80)
    
    print("\n--- TOP RERANKED CHUNKS ---")
    for r in results:
        print()
        print("Final Rerank Score :", round(r["score"], 5))
        print("Source :", r["payload"]["source"])
        print("Page :", r["payload"]["page"])
        print()
        print(r["payload"]["chunk"][:350])
        print("-" * 80)


if __name__ == "__main__":
    mode = "query"
    if len(sys.argv) > 1:
        mode = sys.argv[1]

    if mode == "index":
        index()
    else:
        q = "compressor vibration"
        if len(sys.argv) > 2 and mode == "query":
            q = " ".join(sys.argv[2:])
        elif mode != "query" and mode != "index":
            q = " ".join(sys.argv[1:])
        query_search(q)
