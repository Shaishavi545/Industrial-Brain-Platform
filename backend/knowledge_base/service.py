import os
import shutil
import tempfile
import sys
from pathlib import Path

# Add path to copilot modules
EXTRACTION_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../copilot/extraction_codes"))
if EXTRACTION_DIR not in sys.path:
    sys.path.insert(0, EXTRACTION_DIR)

from pdf_loader import PDFLoader
from splitter import DocumentSplitter
from embedding import EmbeddingModel
from vector_store import VectorStore
from graph_store import GraphStore, GeminiEntityExtractor

# Configure paths based on project structure
STORAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../storage"))
UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../uploads"))
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

class KnowledgeBaseService:
    def __init__(self, embedder, vector_db, graph_store):
        self.embedder = embedder
        self.vector_db = vector_db
        self.graph_store = graph_store
        self.splitter = DocumentSplitter()
        self.extractor = GeminiEntityExtractor()

    def process_new_document(self, filename: str):
        """Processes a single newly uploaded document into the knowledge base incrementally."""
        filepath = os.path.join(UPLOAD_DIR, filename)
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"File {filename} not found.")

        # PDFLoader reads from a folder, so we isolate the file in a temp directory
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_filepath = os.path.join(temp_dir, filename)
            shutil.copy2(filepath, temp_filepath)

            # Load document
            loader = PDFLoader(temp_dir)
            documents = loader.load_documents()

            if not documents:
                return {"chunks_processed": 0, "entities_extracted": 0, "relationships_extracted": 0}

            # Split into chunks
            chunks = self.splitter.split(documents)

            # Embed chunks
            chunks_with_embeddings = self.embedder.embed_documents(chunks)

            # Append to Vector DB
            self.vector_db.upsert(chunks_with_embeddings)

            # Extract entities and update Neo4j
            entities_count = 0
            relationships_count = 0

            for chunk in chunks:
                nodes, relationships = self.extractor.extract(chunk["chunk"])

                for node in nodes:
                    self.graph_store.create_node(
                        label=node["label"],
                        name=node["name"],
                        source=chunk["source"],
                        page=chunk["page"],
                        chunk_id=chunk["id"]
                    )
                    entities_count += 1

                for rel in relationships:
                    self.graph_store.create_relationship(
                        from_label=rel["from_label"],
                        from_name=rel["from"],
                        rel_type=rel["rel"],
                        to_label=rel["to_label"],
                        to_name=rel["to"],
                        source=chunk["source"],
                        page=chunk["page"],
                        chunk_id=chunk["id"]
                    )
                    relationships_count += 1

        return {
            "chunks_processed": len(chunks),
            "entities_extracted": entities_count,
            "relationships_extracted": relationships_count
        }

    def get_stats(self):
        """Returns statistics of the entire knowledge base."""
        num_docs = len(os.listdir(UPLOAD_DIR)) if os.path.exists(UPLOAD_DIR) else 0
        
        try:
            num_chunks = self.vector_db.count()
        except Exception:
            num_chunks = 0

        # Query Neo4j for node and relationship counts
        query_nodes = "MATCH (n) RETURN count(n) as count"
        query_rels = "MATCH ()-[r]->() RETURN count(r) as count"

        nodes_count = 0
        rels_count = 0
        try:
            with self.graph_store.driver.session() as session:
                res = session.run(query_nodes)
                nodes_count = res.single()["count"]
                res2 = session.run(query_rels)
                rels_count = res2.single()["count"]
        except Exception as e:
            print("Neo4j Stats Error:", e)

        return {
            "documents": num_docs,
            "chunks": num_chunks,
            "entities": nodes_count,
            "relationships": rels_count
        }

    def get_graph_data(self):
        """Retrieves nodes and relationships formatted for react-force-graph visualization."""
        query = "MATCH (n) OPTIONAL MATCH (n)-[r]->(m) RETURN n, type(r) as r_type, m"
        
        nodes_dict = {}
        links = []
        try:
            with self.graph_store.driver.session() as session:
                result = session.run(query)
                for record in result:
                    n = record["n"]
                    if n:
                        # Extract node labels and name
                        n_label = list(n.labels)[0] if n.labels else "Unknown"
                        n_name = n.get("name", str(n.element_id))
                        nodes_dict[n_name] = {
                            "id": n_name,
                            "label": n_label,
                            "name": n_name
                        }

                    m = record["m"]
                    r_type = record["r_type"]
                    if m and r_type:
                        m_label = list(m.labels)[0] if m.labels else "Unknown"
                        m_name = m.get("name", str(m.element_id))
                        nodes_dict[m_name] = {
                            "id": m_name,
                            "label": m_label,
                            "name": m_name
                        }
                        links.append({
                            "source": n_name,
                            "target": m_name,
                            "label": r_type
                        })
        except Exception as e:
            print("Neo4j Graph Fetch Error:", e)

        return {
            "nodes": list(nodes_dict.values()),
            "links": links
        }
