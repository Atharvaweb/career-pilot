import asyncio
import inspect
import time
import json
import statistics
import math

from backend import intent_router
from backend.hybrid_classifier import analyse_sponsorship


INTENT_TESTS = [
    ("Find sponsored jobs", "sponsored_jobs"),
    ("Which companies offer visa sponsorship?", "sponsored_jobs"),
    ("Show jobs offering work visa sponsorship", "sponsored_jobs"),
    ("Which jobs match my experience?", "recommendations"),
    ("Recommend jobs based on my CV", "recommendations"),
    ("Show my top job matches", "recommendations"),
    ("What technical skills do I have?", "profile_summary"),
    ("What is my educational background?", "profile_summary"),
    ("Where did I study?", "profile_summary"),
    ("Find Data Analyst jobs in London", "live_search"),
    ("Find Software Engineer jobs in Bristol", "live_search"),
    ("Find AI Engineer jobs in Manchester", "live_search"),
    ("Explain vector databases", "general"),
    ("What is RAG?", "general"),
    ("Explain machine learning", "general"),
]

SPONSORSHIP_TESTS = [
    ("We can sponsor visas", "Offered"),
    ("Visa sponsorship is available.", "Offered"),
    ("We offer Skilled Worker visa sponsorship.", "Offered"),
    ("We cannot sponsor visas.", "Unavailable"),
    ("Visa sponsorship is not available.", "Unavailable"),
    ("We do not provide visa sponsorship.", "Unavailable"),
    ("Visa sponsorship may be considered.", "Conditional"),
    ("Sponsorship depends on candidate eligibility.", "Conditional"),
    ("Visa sponsorship is subject to approval.", "Conditional"),
    ("Python and SQL experience required.", "Unconfirmed"),
    ("We sponsor community events.", "Unconfirmed"),
    ("Without sponsorship for an export license.", "Unconfirmed"),
]


def get_router():
    for name in [
        "detect_intent",
        "classify_intent",
        "route_intent",
        "get_intent",
    ]:
        function = getattr(intent_router, name, None)
        if callable(function):
            return function

    raise ValueError(
        f"Router functions available: {dir(intent_router)}"
    )


async def evaluate(name, tests, function):
    correct = 0
    errors = 0
    latencies = []
    failures = []

    print(f"\n===== {name} =====")

    for question, expected in tests:
        start = time.perf_counter()

        try:
            result = function(question)

            if inspect.isawaitable(result):
                result = await result

            if isinstance(result, dict):
                actual = result.get("status") or result.get("intent")
            elif isinstance(result, tuple):
                actual = result[0]
            else:
                actual = getattr(result, "intent", result)

            elapsed = (time.perf_counter() - start) * 1000
            latencies.append(elapsed)

            if actual == expected:
                correct += 1
                print(f"PASS | {question}")
            else:
                print(f"FAIL | {question}")
                print(f"Expected: {expected} | Actual: {actual}")

                failures.append({
                    "question": question,
                    "expected": expected,
                    "actual": str(actual),
                })

        except Exception as exc:
            errors += 1
            print(f"ERROR | {exc}")

    latencies.sort()

    return {
        "total": len(tests),
        "correct": correct,
        "errors": errors,
        "accuracy_percent": round(correct / len(tests) * 100, 2),
        "median_latency_ms": (
            round(statistics.median(latencies), 2)
            if latencies else None
        ),
        "p95_latency_ms": (
            round(latencies[math.ceil(len(latencies) * 0.95) - 1], 2)
            if latencies else None
        ),
        "failures": failures,
    }


async def main():
    results = {}

    results["intent"] = await evaluate(
        "INTENT CLASSIFICATION",
        INTENT_TESTS,
        get_router(),
    )

    results["sponsorship"] = await evaluate(
        "SPONSORSHIP CLASSIFICATION",
        SPONSORSHIP_TESTS,
        analyse_sponsorship,
    )

    print("\n===== CAREERPILOT BASELINE =====")
    print(json.dumps(results, indent=4))


if __name__ == "__main__":
    asyncio.run(main())