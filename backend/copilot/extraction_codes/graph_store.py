from neo4j import GraphDatabase

class GraphStore:
    def __init__(self, uri="bolt://localhost:7687", user="neo4j", password="password"):
        # You will need to replace the password with your actual Neo4j credentials
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def create_node(self, label, name, source, page, chunk_id):
        """
        Uses MERGE to prevent duplicate nodes.
        Adds document metadata properties upon creation.
        """
        query = f"""
        MERGE (n:{label} {{name: $name}})
        ON CREATE SET n.source = $source, n.page = $page, n.chunk_id = $chunk_id
        RETURN n
        """
        try:
            with self.driver.session() as session:
                session.run(query, name=name, source=source, page=page, chunk_id=chunk_id)
        except Exception as e:
            # We catch connection errors gracefully for local testing if Neo4j isn't running
            print(f"Neo4j Warning: {e}")

    def create_relationship(self, from_label, from_name, rel_type, to_label, to_name, source, page, chunk_id):
        """
        Uses MERGE to prevent duplicate relationships.
        Adds document metadata properties upon creation.
        """
        query = f"""
        MATCH (a:{from_label} {{name: $from_name}})
        MATCH (b:{to_label} {{name: $to_name}})
        MERGE (a)-[r:{rel_type}]->(b)
        ON CREATE SET r.source = $source, r.page = $page, r.chunk_id = $chunk_id
        RETURN r
        """
        try:
            with self.driver.session() as session:
                session.run(query, from_name=from_name, to_name=to_name, source=source, page=page, chunk_id=chunk_id)
        except Exception as e:
            print(f"Neo4j Warning: {e}")

    # ---------------------------------------------------------
    # Retrieval Cypher Queries
    # ---------------------------------------------------------

    def get_sensors_for_equipment(self, equipment_name):
        query = "MATCH (e:Equipment {name:$equipment})-[:HAS_SENSOR]->(s) RETURN s.name AS name, s.source AS source"
        try:
            with self.driver.session() as session:
                result = session.run(query, equipment=equipment_name)
                return [record.data() for record in result]
        except:
            return []

    def get_failures_for_equipment(self, equipment_name):
        query = "MATCH (e:Equipment {name:$equipment})-[:HAS_FAILURE]->(f) RETURN f.name AS name, f.source AS source"
        try:
            with self.driver.session() as session:
                result = session.run(query, equipment=equipment_name)
                return [record.data() for record in result]
        except:
            return []

    def get_procedures_for_equipment(self, equipment_name):
        query = "MATCH (e:Equipment {name:$equipment})-[:HAS_PROCEDURE]->(p) RETURN p.name AS name, p.source AS source"
        try:
            with self.driver.session() as session:
                result = session.run(query, equipment=equipment_name)
                return [record.data() for record in result]
        except:
            return []

    def get_connected_equipment(self):
        query = "MATCH (e)-[:CONNECTED_TO]->(x) RETURN e.name AS source_eq, x.name AS target_eq"
        try:
            with self.driver.session() as session:
                result = session.run(query)
                return [record.data() for record in result]
        except:
            return []

    def search_node_by_name(self, name):
        query = "MATCH (n) WHERE toLower(n.name)=toLower($name) RETURN labels(n) AS labels, n.name AS name, n.source AS source"
        try:
            with self.driver.session() as session:
                result = session.run(query, name=name)
                return [record.data() for record in result]
        except:
            return []


class GeminiEntityExtractor:
    """
    LLM Extractor for the Knowledge Graph pipeline using Gemini.
    Extracts entities and relationships dynamically from the chunk text.
    """
    def __init__(self):
        import os
        from google import genai
        self.api_key = os.getenv("GEMINI_API_KEY")
        if self.api_key:
            self.client = genai.Client(api_key=self.api_key)
        else:
            self.client = None

    def extract(self, chunk_text: str):
        if not self.client:
            print("No GEMINI_API_KEY set, returning empty graph extraction.")
            return [], []

        prompt = f"""
You are an expert industrial knowledge graph extractor. 
Given the following text, extract industrial entities (nodes) and their relationships (edges).
Valid node labels: 'Equipment', 'FailureMode', 'Procedure', 'Instrument'.
Output exactly valid JSON in the following format, with no markdown formatting or backticks, just the raw JSON:
{{
  "nodes": [
    {{"label": "Equipment", "name": "Compressor"}}
  ],
  "relationships": [
    {{"from": "Compressor", "from_label": "Equipment", "rel": "HAS_FAILURE", "to": "High Vibration", "to_label": "FailureMode"}}
  ]
}}

Text:
{chunk_text}
"""
        try:
            from google.genai import types
            response = self.client.models.generate_content(
                model='gemini-3.5-flash',
                contents=prompt
            )
            raw_text = response.text.strip()
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            
            import json
            data = json.loads(raw_text.strip())
            return data.get("nodes", []), data.get("relationships", [])
        except Exception as e:
            print("Extraction error:", e)
            return [], []
