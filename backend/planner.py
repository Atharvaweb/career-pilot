import asyncio
import re
from typing import Literal

from ollama import AsyncClient
from pydantic import BaseModel, Field


class ExecutionPlan(BaseModel):
    keyword: str | None = None
    location: str | None = None

    sponsorship_required: bool
    compare_cv: bool
    analyse_skill_gaps: bool
    generate_cover_letter: bool

    shortlist_size: int = Field(default=5, ge=1, le=10)


client = AsyncClient(host="http://localhost:11434")

def refine_plan(
    question: str,
    plan: ExecutionPlan,
) -> ExecutionPlan:

    job_match = re.search(
        r"\b(?:find|search for|show me|list)\s+"
        r"(?:me\s+)?(?:sponsored\s+)?"
        r"(.+?)\s+(?:jobs?|roles?|positions?|vacancies)\b",
        question,
        re.IGNORECASE,
    )

    location_match = re.search(
        r"\bin\s+([a-zA-Z][a-zA-Z -]*?)"
        r"(?=\s+(?:and|with|offering|based|that)\b|[,.?!]|$)",
        question,
        re.IGNORECASE,
    )

    size_match = re.search(
        r"\b(?:top|best|shortlist)\s+(\d+)\b",
        question,
        re.IGNORECASE,
    )

    if job_match:
        plan.keyword = job_match.group(1).strip()

    if location_match:
        plan.location = location_match.group(1).strip()

    if size_match:
        plan.shortlist_size = min(
            10, max(1, int(size_match.group(1)))
        )

    if job_match:
        plan.sponsorship_required = bool(
            re.search(
                r"\b(sponsored|sponsorship|sponsor|skilled worker)\b",
                question,
                re.IGNORECASE,
            )
        )

        plan.compare_cv = bool(
            re.search(
                r"\b(cv|resume|profile|my experience|"
                r"best match|suitable for me)\b",
                question,
                re.IGNORECASE,
            )
        )
    # A CV comparison alone does not request skill gap analysis
    comparison_only = re.search(
        r"\bcompare\b.*?\b(?:against|with|to)\s+"
        r"my\s+(?:cv|resume|profile)\s*[.!?]*$",
        question,
        re.IGNORECASE,
    )

    gap_requested = re.search(
        r"\b(?:skill gaps?|skills gaps?|missing skills?|"
        r"skills? i lack|weaknesses|gaps?|"
        r"areas for improvement)\b",
        question,
        re.IGNORECASE,
    )

    if comparison_only and not gap_requested:
        plan.analyse_skill_gaps = False
        
    if plan.generate_cover_letter or plan.analyse_skill_gaps:
        plan.compare_cv = True

    return plan
async def create_plan(question: str) -> ExecutionPlan:

    instructions = """
    You are a career workflow planner.

    Convert the user's request into a structured execution plan.

    Rules:
    - Extract the requested job title as keyword.
    - Extract the requested location.
    - Set sponsorship_required to true only when requested.
    - Set compare_cv to true for personalised job matching.
    - Set analyse_skill_gaps to true when skill analysis is requested.
    - Set generate_cover_letter to true only when explicitly requested.
    - Extract the requested number of shortlisted jobs.
    - Default shortlist_size to 5.
    - Use null for missing keyword or location.
    - Do not invent requirements.
    - Do not answer the user's question.
    """

    response = await client.chat(
        model="llama3.2:3b",
        messages=[
            {"role": "system", "content": instructions},
            {"role": "user", "content": question},
        ],
        format=ExecutionPlan.model_json_schema(),
        options={
            "temperature": 0,
            "num_ctx": 2048,
            "num_predict": 250,
        },
    )

    plan = ExecutionPlan.model_validate_json(
        response.message.content or ""
    )

    return refine_plan(question, plan)


def build_steps(plan: ExecutionPlan) -> list[str]:
    steps = []

    if plan.compare_cv or plan.analyse_skill_gaps or plan.generate_cover_letter:
        steps.append("load_profile")

    steps.append("search_jobs")

    if plan.sponsorship_required:
        steps.append("verify_sponsorship")

    if plan.compare_cv:
        steps.append("rank_jobs")

    steps.append("shortlist_jobs")

    if plan.analyse_skill_gaps:
        steps.append("analyse_skill_gaps")

    if plan.generate_cover_letter:
        steps.append("generate_cover_letter")

    return steps


async def main():
    while True:
        question = input("\nYou: ").strip()

        if question.lower() in {"exit", "quit"}:
            break

        if not question:
            continue

        plan = await create_plan(question)

        print("\n===== STRUCTURED PLAN =====")
        print(plan.model_dump_json(indent=4))

        print("\n===== EXECUTION ORDER =====")

        for index, step in enumerate(build_steps(plan), start=1):
            print(f"{index}. {step}")


if __name__ == "__main__":
    asyncio.run(main())