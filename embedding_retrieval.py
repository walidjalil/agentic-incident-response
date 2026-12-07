#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 08:46:51 2026

@author: walidajalil
"""

from incident_tools import HADOOP_DIR
from incident_tools import load_application_log_chunks
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

# Import Universally Unique Identifier:
from uuid import uuid5, NAMESPACE_URL


def index_all_applications():
    for app_dir in sorted(HADOOP_DIR.iterdir()):
        if not app_dir.is_dir():
            continue

        app = app_dir.name

        if is_application_indexed(app):
            print(f"Skipping {app}: already indexed")
            continue

        print(f"Indexing {app}")

        count = index_application(app)

        print(f"Indexed {count} chunks")


def embed_application(app):
    chunks = load_application_log_chunks(app, chunk_size=50, overlap=10)

    texts = [chunk["text"] for chunk in chunks]

    embeddings = model.encode(
        texts, batch_size=1, normalize_embeddings=True, show_progress_bar=True
    )

    return chunks, embeddings


def index_application(app):
    chunks, embeddings = embed_application(app)

    points = []
    for chunk, embedding in zip(chunks, embeddings):
        point_id = str(
            uuid5(
                NAMESPACE_URL, f"{app}/{chunk['source']}/{chunk['start_line']}"
            )
        )
        point = PointStruct(
            id=point_id,
            vector=embedding.tolist(),
            payload={"application_id": app, **chunk},
        )
        points.append(point)

    client.upsert(collection_name=collection_name, points=points)

    return len(points)


def count_indexed_chunks(app):
    result = client.count(
        collection_name=collection_name,
        count_filter=Filter(
            must=[
                FieldCondition(
                    key="application_id", match=MatchValue(value=app)
                )
            ]
        ),
        exact=True,
    )

    return result.count


def is_application_indexed(app):
    chunks = load_application_log_chunks(app, chunk_size=50, overlap=10)

    return len(chunks) == count_indexed_chunks(app)


# USE BGE-M3. A model capable of hybrid serch.
model = SentenceTransformer("BAAI/bge-m3")

# create a Qdrant client and a folder called vector_db
client = QdrantClient(path="./vector_db")

collection_name = "hadoop_chunks_50_10"

if not client.collection_exists(collection_name):
    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=1024, distance=Distance.COSINE),
    )

print("---------------------------------------------------")


# Dense retrieval:
from qdrant_client.models import Filter, FieldCondition, MatchValue


def search_logs_dense(app, query, limit=5):
    limit = min(limit, 10)
    query_embedding = model.encode(query, normalize_embeddings=True)

    query_filter = Filter(
        must=[
            FieldCondition(key="application_id", match=MatchValue(value=app))
        ]
    )

    results = client.query_points(
        collection_name=collection_name,
        query=query_embedding.tolist(),
        query_filter=query_filter,
        limit=limit,
    ).points

    matches = []

    for result in results:
        matches.append({**result.payload, "score": result.score})

    return matches


if __name__ == "__main__":
    try:
        index_all_applications()
    finally:
        client.close()
