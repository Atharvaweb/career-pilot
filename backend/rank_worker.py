"""Run the two ranking models in a short-lived process on the local CPU."""
import asyncio
import json
import sys

import httpx
from sentence_transformers import SentenceTransformer

from backend.async_job_search import concurrent_search
from backend.job_matcher import (
    MODEL_NAME, bm25_search, build_candidate_text,
    reciprocal_rank_fusion, semantic_search,
)
from backend.job_processing import is_senior_job, is_uk_job, prepare_job
from backend.reranker import rerank_jobs


async def rank(profile):
    async with httpx.AsyncClient(timeout=30) as client:
        batches = await concurrent_search(client)
    if not batches or any(batch is None for batch in batches):
        raise RuntimeError("Incomplete employer feeds")

    skills = profile["technical_skills"]
    jobs = [
        prepare_job(job, skills)
        for batch in batches for job in batch
        if is_uk_job(job) and not is_senior_job(job)
    ]
    if not jobs:
        return []

    query = build_candidate_text(profile)
    docs = [f"{j['title']}. Relevant skills: {', '.join(j['matched_skills'])}" for j in jobs]
    model = SentenceTransformer(MODEL_NAME, device="cpu")
    rankings = reciprocal_rank_fusion([
        bm25_search(query, docs),
        semantic_search(query, docs, model),
    ])
    del model
    shortlist = [jobs[i] for i, _ in rankings[:15]]
    return rerank_jobs(query, shortlist, skills)[:10]


if __name__ == "__main__":
    profile = json.load(sys.stdin.buffer)
    print("RESULT " + json.dumps(asyncio.run(rank(profile)), ensure_ascii=True))
