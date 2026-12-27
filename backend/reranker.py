import re

from sentence_transformers import CrossEncoder


MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"


def select_passages(
    description: str,
    skills: list[str],
) -> list[str]:

    words = description.split()

    if not words:
        return [""]

    passages = [
        " ".join(words[i:i + 120])
        for i in range(0, len(words), 100)
    ]

    def relevance(passage: str) -> int:
        return sum(
            bool(re.search(
                rf"(?<!\w){re.escape(skill)}(?!\w)",
                passage,
                re.IGNORECASE,
            ))
            for skill in skills
        )

    return sorted(
        passages,
        key=relevance,
        reverse=True,
    )[:2]


def rerank_jobs(
    candidate: str,
    jobs: list[dict],
    skills: list[str],
) -> list[dict]:

    if not jobs:
        return []

    print("\nLoading cross-encoder...")

    model = CrossEncoder(
        MODEL_NAME,
        device="cpu",
    )

    pairs = []
    job_indices = []

    for index, job in enumerate(jobs):
        passages = select_passages(
            job["description"],
            skills,
        )

        for passage in passages:
            document = f"{job['title']}. {passage}"

            pairs.append((candidate, document))
            job_indices.append(index)

    scores = model.predict(
        pairs,
        batch_size=4,
        show_progress_bar=True,
    )

    best_scores = {}

    for index, score in zip(job_indices, scores):
        best_scores[index] = max(
            best_scores.get(index, float("-inf")),
            float(score),
        )

    ranked_jobs = []

    for index, job in enumerate(jobs):
        ranked_jobs.append({
            **job,
            "rerank_score": best_scores[index],
            "original_rank": index + 1,
        })

    return sorted(
        ranked_jobs,
        key=lambda job: job["rerank_score"],
        reverse=True,
    )