import asyncio
import httpx
import re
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
    irrelevant_contexts = (
        "export license",
        "export licence",
        "export control",
        "event sponsorship",
        "educational sponsorship",
        "marketing sponsorship",
    )

    immigration_terms = (
        "visa",
        "skilled worker",
        "immigration",
        "work permit",
        "right to work",
    )

    relevant = []

    sentences = re.split(
        r"(?<=[.!?])\s+|\n+",
        description,
    )

    for sentence in sentences:
        sentence = sentence.strip()
        text = sentence.casefold()

        text = re.sub(
            r"\bsponsor(?:s|ed|ing|ship\s+of)?\s+"
            r"(?:(?:the|a|an|our|local|community|charity|sporting|tech)\s+)*"
            r"(?:events?|conferences?|meetups?|hackathons?|festivals?)\b"
            r"|\b(?:events?|conferences?|meetups?|hackathons?|festivals?)\s+sponsorship\b",
            " ",
            text,
        )

        if not any(
            keyword in text
            for keyword in SPONSORSHIP_KEYWORDS
        ):
            continue

        unrelated = any(
            term in text
            for term in irrelevant_contexts
        )

        visa_related = any(
            term in text
            for term in immigration_terms
        )

        if unrelated and not visa_related:
            continue

        relevant.append(sentence)

    return relevant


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