import asyncio
import httpx

from ollama import ResponseError
from pydantic import ValidationError

from backend.llm_classifier import classify_with_llm
from backend.sponsorship import (
    classify_sponsorship,
    clean_description,
    fetch_job_details,
)


SPONSORSHIP_KEYWORDS = (
    "sponsor",
    "visa",
    "skilled worker",
    "right to work",
    "work permit",
    "immigration",
    "work authorisation",
    "work authorization",
)


def extract_relevant_lines(description: str) -> list[str]:
    return [
        line.strip()
        for line in description.splitlines()
        if any(
            keyword in line.casefold()
            for keyword in SPONSORSHIP_KEYWORDS
        )
    ]


async def analyse_sponsorship(description: str) -> dict:
    relevant_lines = extract_relevant_lines(description)

    if not relevant_lines:
        return {
            "status": "Unconfirmed",
            "evidence": None,
            "method": "keyword_filter",
        }

    relevant_text = "\n".join(relevant_lines)

    result = classify_sponsorship(relevant_text)

    if len(relevant_lines) == 1 and result["status"] == "Offered":
        return result

    return await classify_with_llm(relevant_text)

async def get_sponsorship_details(
    company: str,
    job_id: int,
) -> dict:

    try:
        job = await fetch_job_details(company, job_id)

        description = clean_description(
            job.get("content") or ""
        )

        return await analyse_sponsorship(description)

    except (
        httpx.HTTPError,
        ConnectionError,
        ResponseError,
        ValidationError,
        ValueError,
    ) as exc:
        print(f"Sponsorship check failed for {job_id}: {exc}")

        return {
            "status": "Unconfirmed",
            "evidence": None,
            "method": "error",
        }

async def main():
    job = await fetch_job_details("monzo", 7996955)

    description = clean_description(job["content"])

    examples = [
        ("Live Monzo vacancy", description),
        (
            "Conditional example",
            "For exceptional candidates, we are willing to consider "
            "supporting applications under the Skilled Worker route.",
        ),
        (
            "No sponsorship information",
            "We are hiring a Python developer with SQL experience.",
        ),
        (
            "Negative example",
            "Unfortunately, we cannot provide visa sponsorship "
            "for this position.",
        ),
    ]

    for name, text in examples:
        print(f"\n{name}")
        print("-" * 40)

        result = await analyse_sponsorship(text)

        for key, value in result.items():
            print(f"{key}: {value}")


if __name__ == "__main__":
    asyncio.run(main())