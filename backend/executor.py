import asyncio
from typing import TypedDict
from backend.skill_gap import extract_requirements, compare_skills
from langgraph.graph import StateGraph, START, END
from backend.cover_letter import create_cover_letter
from backend.planner import create_plan, build_steps, ExecutionPlan
from backend.database import get_profile
from backend.tools import search_live_jobs
from backend.hybrid_classifier import get_sponsorship_details
from backend.sponsorship import fetch_job_details, clean_description
from backend.job_processing import extract_matching_skills


class AgentState(TypedDict, total=False):
    plan: ExecutionPlan
    profile: dict
    jobs: list[dict]
    error: str


def load_profile(state: AgentState):
    print("Loading candidate profile...")

    saved = get_profile()

    if not saved:
        return {"error": "Please upload your CV first."}

    return {"profile": saved["profile"]}


async def search_jobs(state: AgentState):
    plan = state["plan"]

    print(f"Searching for {plan.keyword} in {plan.location}...")

    jobs = await search_live_jobs(
        keyword=plan.keyword or "",
        location=plan.location or "",
    )

    print("Vacancies retrieved:", len(jobs))

    return {"jobs": jobs}


async def verify_sponsorship(state: AgentState):
    print("Verifying sponsorship...")

    sponsored = []

    for job in state["jobs"][:15]:
        result = await get_sponsorship_details(
            job["company"],
            job["id"],
        )

        evidence = result.get("evidence")

        if (
            result.get("status") == "Offered"
            and isinstance(evidence, str)
            and evidence.strip()
        ):
            sponsored.append({
                **job,
                "sponsorship": "Offered",
                "evidence": evidence.strip(),
            })

    print("Explicit sponsorship matches:", len(sponsored))

    return {"jobs": sponsored}

def hybrid_rank(profile: dict, jobs: list[dict]) -> list[dict]:
    from sentence_transformers import SentenceTransformer

    from backend.job_matcher import (
        MODEL_NAME,
        build_candidate_text,
        bm25_search,
        semantic_search,
        reciprocal_rank_fusion,
    )

    from backend.reranker import rerank_jobs

    candidate = build_candidate_text(profile)

    documents = [
        f"{job['title']}. "
        f"Relevant skills: {', '.join(job['matched_skills'])}"
        for job in jobs
    ]

    print("Running BM25 retrieval...")
    keyword_results = bm25_search(candidate, documents)

    print("Running semantic retrieval...")
    model = SentenceTransformer(MODEL_NAME, device="cpu")

    semantic_results = semantic_search(
        candidate,
        documents,
        model,
    )

    del model

    print("Combining rankings using RRF...")

    combined = reciprocal_rank_fusion(
        [keyword_results, semantic_results]
    )

    shortlisted = [
        jobs[index]
        for index, score in combined[:15]
    ]

    print("Running cross-encoder reranking...")

    return rerank_jobs(
        candidate,
        shortlisted,
        profile["technical_skills"],
    )


async def rank_jobs(state: AgentState):
    profile = state["profile"]
    jobs = state["jobs"]

    if not jobs:
        return {"jobs": []}

    print("Extracting job requirements...")

    prepared = []

    for job in jobs[:15]:
        details = await fetch_job_details(
            job["company"],
            job["id"],
        )

        description = clean_description(
            details.get("content") or ""
        )

        matched = extract_matching_skills(
            description,
            profile["technical_skills"],
        )

        prepared.append({
            **job,
            "description": description,
            "matched_skills": matched,
        })

    if len(prepared) == 1:
        return {"jobs": prepared}

    ranked = await asyncio.to_thread(
        hybrid_rank,
        profile,
        prepared,
    )

    return {"jobs": ranked}


def shortlist_jobs(state: AgentState):
    size = state["plan"].shortlist_size

    print(f"Shortlisting up to {size} vacancies...")

    return {"jobs": state["jobs"][:size]}

async def analyse_skill_gaps(state: AgentState):
    print("Analysing skill gaps...")

    profile = state["profile"]
    jobs = state.get("jobs", [])

    analysed = []

    for job in jobs:
        print(f"Analysing: {job['title']}")

        requirements = await extract_requirements(
            job["description"]
        )

        gaps = compare_skills(
            profile["technical_skills"],
            requirements,
        )

        analysed.append({
            **job,
            "skill_gap": gaps,
        })

    return {"jobs": analysed}

async def generate_cover_letter(state: AgentState):
    jobs = state.get("jobs", [])

    if not jobs:
        return {"jobs": []}

    print("Generating cover letter for the best match...")

    best_job = jobs[0]

    letter = await create_cover_letter(
        state["profile"],
        best_job,
    )

    updated_job = {
        **best_job,
        "cover_letter": letter,
    }

    return {
        "jobs": [updated_job, *jobs[1:]]
    }

TOOLS = {
    "load_profile": load_profile,
    "search_jobs": search_jobs,
    "verify_sponsorship": verify_sponsorship,
    "rank_jobs": rank_jobs,
    "shortlist_jobs": shortlist_jobs,
    "analyse_skill_gaps": analyse_skill_gaps,
    "generate_cover_letter": generate_cover_letter,
}


def build_workflow(steps: list[str]):
    graph = StateGraph(AgentState)

    for step in steps:
        graph.add_node(step, TOOLS[step])

    graph.add_edge(START, steps[0])

    for current, following in zip(steps, steps[1:]):
        graph.add_conditional_edges(
            current,
            lambda state: "stop" if state.get("error") else "continue",
            {
                "stop": END,
                "continue": following,
            },
        )

    graph.add_edge(steps[-1], END)

    return graph.compile()


async def execute_plan(question: str):
    plan = await create_plan(question)

    if not plan.keyword:
        return {"error": "Please specify a job title."}

    steps = build_steps(plan)

    unsupported = [
        step for step in steps
        if step not in TOOLS
    ]

    if unsupported:
        return {
            "error": f"Coming soon: {', '.join(unsupported)}"
        }

    print("\nExecution plan:")

    for index, step in enumerate(steps, start=1):
        print(f"{index}. {step}")

    print("\nExecuting workflow...\n")

    workflow = build_workflow(steps)

    return await workflow.ainvoke({"plan": plan})

async def main():
    question = input("\nYou: ")

    result = await execute_plan(question)

    if result.get("error"):
        print(result["error"])
        return

    print("\n===== FINAL SHORTLIST =====")

    if not result["jobs"]:
        print("No matching vacancies found.")
        return

    for job in result["jobs"]:
        print("\nTitle:", job["title"])
        print("Company:", job["company"])
        print("Location:", job["location"])
        print("Apply:", job["url"])

        if "matched_skills" in job:
            print("Matched skills:", job["matched_skills"])

        if "skill_gap" in job:
            gaps = job["skill_gap"]

            print("\nSkill gap analysis")
            print("Matched requirements:", gaps["matched_required"])
            print("Required skills not evidenced:", gaps["missing_required"])
            print("Preferred skills not evidenced:", gaps["missing_preferred"])
        if "cover_letter" in job:
            print("\n===== COVER LETTER DRAFT =====\n")
            print(job["cover_letter"])
        if "sponsorship" in job:
            print("Sponsorship:", job["sponsorship"])
            print("Evidence:", job["evidence"])


if __name__ == "__main__":
    asyncio.run(main())