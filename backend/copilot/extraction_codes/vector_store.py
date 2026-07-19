from typing import List, Dict
import hashlib

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
)


class VectorStore:

    def __init__(
        self,
        vector_size: int,
        collection_name: str = "industrial_brain",
        path: str = "./storage/qdrant",
    ):

        self.collection_name = collection_name
        self.vector_size = vector_size

        self.client = QdrantClient(path=path)

        self._create_collection()

    # -------------------------------------------------------
    # Collection
    # -------------------------------------------------------

    def _create_collection(self):

        collections = self.client.get_collections().collections

        collection_names = [c.name for c in collections]

        if self.collection_name not in collection_names:

            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )

            print(f"[OK] Created collection: {self.collection_name}")

        else:

            print(f"[OK] Collection already exists: {self.collection_name}")

    # -------------------------------------------------------
    # Reset Collection
    # -------------------------------------------------------

    def reset(self):

        try:

            self.client.delete_collection(self.collection_name)

            print("[DEL] Collection deleted.")

        except Exception:

            pass

        self._create_collection()

    # -------------------------------------------------------
    # Count vectors
    # -------------------------------------------------------

    def count(self):

        info = self.client.get_collection(self.collection_name)

        return info.points_count

    # -------------------------------------------------------
    # Upsert
    # -------------------------------------------------------

    def upsert(
        self,
        documents: List[Dict],
        batch_size: int = 128,
    ):

        points = []

        for doc in documents:

            point = PointStruct(

                id=int(
                    hashlib.md5(
                        doc["id"].encode()
                    ).hexdigest(),
                    16,
                )
                % (2**31),

                vector=doc["embedding"],

                payload={

                    "id": doc["id"],

                    "source": doc["source"],

                    "page": doc["page"],

                    "chunk": doc["chunk"],

                    "doc_type": doc.get(
                        "doc_type",
                        "",
                    ),

                    "path": doc.get(
                        "path",
                        "",
                    ),
                },
            )

            points.append(point)

        for i in range(0, len(points), batch_size):

            batch = points[i : i + batch_size]

            self.client.upsert(

                collection_name=self.collection_name,

                points=batch,

                wait=True,

            )

        print(f"[OK] Inserted {len(points)} vectors.")

    # -------------------------------------------------------
    # Search
    # -------------------------------------------------------

    def search(

        self,

        query_vector,

        limit=5,

    ):

        hits = self.client.query_points(

            collection_name=self.collection_name,

            query=query_vector,

            limit=limit,

        )

        results = []

        for hit in hits.points:

            results.append(

                {

                    "score": hit.score,

                    "payload": hit.payload,

                }

            )

        return results