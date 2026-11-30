#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Nov 30 08:46:51 2026

@author: walidajalil
"""

from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct


# USE BGE-M3. A model capable of hybrid serch.
model = SentenceTransformer("BAAI/bge-m3")

documents = [
    "DataNode lost connection to NameNode",
    "Disk space exhausted on worker node",
    "Application completed successfully",
    "Connection refused by remote host",
    "Heartbeat timeout detected",
]

embeddings = model.encode(documents, normalize_embeddings=True)

print(embeddings.shape)
print(embeddings[0])


query = "Network communication failure"

query_embedding = model.encode(query, normalize_embeddings=True)
# Since the embedding vectors are normalized, cosine simlarity equals scalar product.
scores = embeddings @ query_embedding

for idx in scores.argsort()[::-1]:
    print(f"{scores[idx]:.4f} | {documents[idx]}")
print("---------------------------------------------------")
# create a Qdrant client and a folder called vector_db
client = QdrantClient(path="./vector_db")

# Collections are like tables in SQL.
collection_name = "hadoop_logs"

if not client.collection_exists(collection_name):
    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=1024, distance=Distance.COSINE),
    )

# A point is equivalent to a row in a table. Mainly consists of 3 items: id, vector and payload.
points = [
    PointStruct(
        id=i, vector=embedding.tolist(), payload={"text": documents[i]}
    )
    for i, embedding in enumerate(embeddings)
]

client.upsert(collection_name=collection_name, points=points)

# Search in the vector db:
results = client.query_points(
    collection_name=collection_name, query=query_embedding.tolist(), limit=5
).points

for result in results:
    print(f"{result.score:.4f} | {result.payload['text']}")

client.close()
