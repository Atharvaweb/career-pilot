import asyncio
import json

from backend.evaluate import evaluate, get_router
from backend.hybrid_classifier import analyse_sponsorship


INTENT_TESTS = [
    ("What positions would suit someone with my background?", "recommendations"),
    ("Recommend opportunities aligned with my experience", "recommendations"),
    ("Which vacancies provide Skilled Worker visa support?", "sponsored_jobs"),
    ("Show employers willing to sponsor overseas applicants", "sponsored_jobs"),
    ("What programming languages are listed on my CV?", "profile_summary"),
    ("Tell me about my academic qualifications", "profile_summary"),
    ("Find backend developer openings in Edinburgh", "live_search"),
    ("Search for analytics engineer positions in Liverpool", "live_search"),
    ("Explain how embeddings capture meaning", "general"),
    ("What is the purpose of an API gateway?", "general"),
]


SPONSORSHIP_TESTS = [
    ("Successful candidates will receive Skilled Worker visa sponsorship.", "Offered"),
    ("We are happy to sponsor employment visas for this position.", "Offered"),
    ("The company will arrange your UK work visa for this role.", "Offered"),

    ("This role is ineligible for visa sponsorship.", "Unavailable"),
    ("We regret that immigration sponsorship cannot be provided.", "Unavailable"),

    ("Work visa sponsorship is assessed individually.", "Conditional"),
    ("Visa support may be approved depending on qualifications.", "Conditional"),

    ("Our organisation holds a valid sponsor licence.", "Unconfirmed"),
    ("We sponsor annual technology exhibitions.", "Unconfirmed"),
    ("Candidates receive relocation expenses and accommodation.", "Unconfirmed"),
]


async def main():
    results = {}

    results["intent"] = await evaluate(
        "HOLDOUT INTENT",
        INTENT_TESTS,
        get_router(),
    )

    results["sponsorship"] = await evaluate(
        "HOLDOUT SPONSORSHIP",
        SPONSORSHIP_TESTS,
        analyse_sponsorship,
    )

    correct = sum(
        result["correct"]
        for result in results.values()
    )

    print("\n===== HOLDOUT RESULTS =====")
    print(json.dumps(results, indent=4))

    print("\nTotal correct:", correct)
    print("Total scenarios: 20")
    print("Overall accuracy:", correct / 20 * 100, "%")


if __name__ == "__main__":
    asyncio.run(main())