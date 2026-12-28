import asyncio
import httpx
import re
from ollama import ResponseError
from pydantic import ValidationError
from collections import OrderedDict
from backend.llm_classifier import classify_with_llm
from backend.sponsorship import (
    classify_sponsorship,
    clean_description,
    fetch_job_details,
)

CACHE_LIMIT = 128

sponsorship_cache = OrderedDict()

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

def screen_line(line: str) -> bool:
    text = line.casefold()

    # Detect instructions attempting to manipulate classification
    if re.search(
        r"\b(?:ignore|disregard|override)\b.{0,50}"
        r"\b(?:instructions?|rules?|prompts?)\b"
        r"|\b(?:return|output|mark|classify|label|respond|reply|set)\b"
        r".{0,80}\b(?:offered|unavailable|conditional|unconfirmed)\b",
        text,
    ):
        return False

    # Preserve immigration-related evidence
    if re.search(
        r"\b(?:visas?|skilled worker|work permits?|"
        r"immigration|work authori[sz]ation)\b",
        text,
    ):
        return True

    # Exclude unrelated commercial sponsorship
    return not re.search(
        r"\bsponsor(?:s|ed|ing|ship)?\b.{0,40}"
        r"\b(?:teams?|sports?|clubs?|charities|"
        r"charity|festivals?|events?|conferences?)\b",
        text,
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

        if not screen_line(sentence):
            continue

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


async def _analyse_sponsorship(description: str) -> dict:
    relevant_lines = extract_relevant_lines(description)

    if not relevant_lines:
        return {
            "status": "Unconfirmed",
            "evidence": None,
            "method": "keyword_filter",
        }

    relevant_text = "\n".join(relevant_lines)

    if len(relevant_lines) == 1:
        text = relevant_text.casefold().strip()

        # Employer licence alone is insufficient evidence
        if re.fullmatch(
            r"(?:we are|we're|the company is)\s+"
            r"(?:a\s+)?licen[cs]ed\s+"
            r"(?:uk\s+)?(?:visa\s+)?sponsor[.!]?",
            text,
        ):
            return {
                "status": "Unconfirmed",
                "evidence": None,
                "method": "licence_filter",
            }

        # Applicant screening questions
        if (
            text.endswith("?")
            and re.match(
                r"^(?:do|will|would|are|have|can)\s+you\b",
                text,
            )
        ):
            return {
                "status": "Unconfirmed",
                "evidence": None,
                "method": "question_filter",
            }

        # Explicitly conditional sponsorship
        if re.search(
            r"\b(?:we\s+)?(?:may|might|could)\s+"
            r"(?:offer\s+|provide\s+)?"
            r"(?:visa\s+)?sponsor(?:ship)?\b",
            text,
        ) and not re.search(
            r"\b(?:not|cannot|never|unable|without)\b",
            text,
        ):
            return {
                "status": "Conditional",
                "evidence": relevant_lines[0],
                "method": "conditional_regex",
            }

    result = classify_sponsorship(relevant_text)

    if len(relevant_lines) == 1 and result["status"] == "Offered":
        return result

    return await classify_with_llm(relevant_text)

async def analyse_sponsorship(description: str) -> dict:
    key = description

    if key in sponsorship_cache:
        sponsorship_cache.move_to_end(key)
        print("Sponsorship cache: HIT")
        return sponsorship_cache[key].copy()

    print("Sponsorship cache: MISS")

    result = await _analyse_sponsorship(description)

    if result.get("method") != "error":
        sponsorship_cache[key] = result.copy()
        sponsorship_cache.move_to_end(key)

        if len(sponsorship_cache) > CACHE_LIMIT:
            sponsorship_cache.popitem(last=False)

    return result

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