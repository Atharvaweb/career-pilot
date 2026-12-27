import asyncio
import re
from backend.reranker import rerank_jobs
from backend.job_processing import (
    is_uk_job,
    is_senior_job,
    prepare_job,
)

import faiss
import httpx
import numpy as np

from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from backend.async_job_search import concurrent_search
from backend.database import get_profile


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def tokenise(text: str) -> list[str]:
    return re.findall(r"[a-z0-9+#]+", text.casefold())


def build_candidate_text(profile: dict) -> str:
    skills = ", ".join(profile["technical_skills"])

    projects = ", ".join(
        project["name"]
        for project in profile["projects"]
    )

    experience = ", ".join(
        job["role"]
        for job in profile["experience"]
    )

    return (
        f"Target roles: Applied AI Engineer, Machine Learning "
        f"Engineer, Data Scientist, Data Engineer, Data Analyst. "
        f"Skills: {skills}. "
        f"Projects: {projects}. "
        f"Experience: {experience}."
    )


def bm25_search(query: str, documents: list[str]) -> list[int]:
    corpus = [tokenise(doc) for doc in documents]

    bm25 = BM25Okapi(corpus)
    scores = bm25.get_scores(tokenise(query))

    return [
        int(index)
        for index in np.argsort(-scores)
        if scores[index] > 0
    ]


def semantic_search(
    query: str,
    documents: list[str],
    model: SentenceTransformer,
) -> list[int]:

    embeddings = model.encode(
        documents,
        normalize_embeddings=True,
        batch_size=16,
        show_progress_bar=True,
    )

    query_vector = model.encode(
        [query],
        normalize_embeddings=True,
    )

    index = faiss.IndexFlatIP(embeddings.shape[1])

    index.add(np.asarray(embeddings, dtype="float32"))

    _, indices = index.search(
        np.asarray(query_vector, dtype="float32"),
        len(documents),
    )

    return indices[0].tolist()


def reciprocal_rank_fusion(
    rankings: list[list[int]],
    k: int = 60,
) -> list[tuple[int, float]]:

    scores = {}

    for ranking in rankings:
        for rank, index in enumerate(ranking, start=1):
            scores[index] = (
                scores.get(index, 0) + 1 / (k + rank)
            )

    return sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

async def main():
    saved_profile = get_profile()

    if not saved_profile:
        print("Upload your CV first.")
        return

    profile = saved_profile["profile"]
    candidate = build_candidate_text(profile)
    skills = profile["technical_skills"]

    print("Candidate:", profile["name"])

    async with httpx.AsyncClient(timeout=30) as client:
        results = await concurrent_search(client)

    jobs = [
        job
        for batch in results
        if batch is not None
        for job in batch
    ]

    print("Total vacancies:", len(jobs))

    uk_jobs = [
        job for job in jobs
        if is_uk_job(job)
    ]

    print("UK vacancies:", len(uk_jobs))

    eligible_jobs = [
        job for job in uk_jobs
        if not is_senior_job(job)
    ]

    print("After seniority filtering:", len(eligible_jobs))

    prepared_jobs = [
        prepare_job(job, skills)
        for job in eligible_jobs
    ]

    if not prepared_jobs:
        print("No matching vacancies found.")
        return

    documents = [
        f"{job['title']}. "
        f"Relevant skills: {', '.join(job['matched_skills'])}"
        for job in prepared_jobs
    ]

    model = SentenceTransformer(
        MODEL_NAME,
        device="cpu",
    )

    keyword_ranking = bm25_search(
        candidate,
        documents,
    )

    semantic_ranking = semantic_search(
        candidate,
        documents,
        model,
    )

    hybrid_ranking = reciprocal_rank_fusion(
        [keyword_ranking, semantic_ranking]
    )

    shortlisted_jobs = [
        prepared_jobs[index]
        for index, score in hybrid_ranking[:15]
    ]

    print("\nShortlisted jobs:", len(shortlisted_jobs))

    reranked = rerank_jobs(
        candidate,
        shortlisted_jobs,
        skills,
    )

    print("\n===== CROSS-ENCODER RESULTS =====")

    for rank, job in enumerate(reranked[:10], start=1):

        print(f"\nNew rank: {rank}")
        print("Previous rank:", job["original_rank"])
        print("Title:", job["title"])
        print("Company:", job["company"])
        print("Location:", job["location"])
        print("Score:", round(job["rerank_score"], 4))
        print("Skills:", ", ".join(job["matched_skills"]))
        print("Apply:", job["url"])


if __name__ == "__main__":
    asyncio.run(main())