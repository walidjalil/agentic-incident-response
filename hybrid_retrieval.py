#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Dec  2 14:44:39 2026

@author: walidajalil
"""

from incident_tools import search_logs_bm25_v2
from embedding_retrieval import search_logs_dense
from embedding_retrieval import client


def reciprocal_rank_fusion(bm25_ranking, dense_ranking, k=60):
    scores = {}
    chunks = {}

    for ranking in [bm25_ranking, dense_ranking]:
        for rank, chunk in enumerate(ranking, start=1):
            if "source" not in chunk:
                continue

            chunk_id = (
                chunk["source"],
                chunk["start_line"],
                chunk["end_line"],
            )

            if chunk_id not in scores:
                scores[chunk_id] = 0.0
                chunks[chunk_id] = chunk

            scores[chunk_id] += 1 / (k + rank)

    ranked_ids = sorted(
        scores, key=lambda chunk_id: scores[chunk_id], reverse=True
    )

    return [
        {**chunks[chunk_id], "rrf_score": scores[chunk_id]}
        for chunk_id in ranked_ids
    ]


def search_logs_hybrid(app, query, limit=5):
    limit = min(limit, 10)
    candidate_limit = 10

    bm25_ranking = search_logs_bm25_v2(
        app, query, limit=candidate_limit, chunk_size=50, overlap=10
    )

    dense_ranking = search_logs_dense(app, query, limit=candidate_limit)

    hybrid_ranking = reciprocal_rank_fusion(bm25_ranking, dense_ranking, k=60)

    return hybrid_ranking[:limit]


if __name__ == "__main__":
    try:
        app = "application_1445062781478_0011"
        query = "container"

        matches = search_logs_hybrid(app, query, limit=5)

        for match in matches:
            print("Source:", match["source"])
            print("Start line:", match["start_line"])
            print("End line:", match["end_line"])
            print("RRF score:", match["rrf_score"])
            print(
                "-----------------------------------------------------------"
            )
            print(" ")

    finally:
        client.close()
