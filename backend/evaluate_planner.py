import asyncio
import json
import statistics
import time
import math

from backend.planner import create_plan, build_steps


# Question, keyword, location, sponsorship,
# CV comparison, skill gaps, cover letter, shortlist size

TESTS = [
    (
        "Find Data Analyst jobs in London.",
        "Data Analyst", "London",
        False, False, False, False, 5,
    ),
    (
        "Find Python Developer jobs in Bristol.",
        "Python Developer", "Bristol",
        False, False, False, False, 5,
    ),
    (
        "List Data Engineer vacancies in Manchester.",
        "Data Engineer", "Manchester",
        False, False, False, False, 5,
    ),
    (
        "Find AI Engineer roles in Birmingham.",
        "AI Engineer", "Birmingham",
        False, False, False, False, 5,
    ),
    (
        "Find Software Engineer jobs in Leeds.",
        "Software Engineer", "Leeds",
        False, False, False, False, 5,
    ),

    (
        "Find sponsored AI Engineer jobs in London.",
        "AI Engineer", "London",
        True, False, False, False, 5,
    ),
    (
        "Find sponsored Data Analyst roles in Bristol.",
        "Data Analyst", "Bristol",
        True, False, False, False, 5,
    ),
    (
        "Find Data Scientist jobs in Manchester with visa sponsorship.",
        "Data Scientist", "Manchester",
        True, False, False, False, 5,
    ),
    (
        "List sponsored Python Developer vacancies in Cardiff.",
        "Python Developer", "Cardiff",
        True, False, False, False, 5,
    ),

    (
        "Find Analyst jobs in London and shortlist the best 3 based on my CV.",
        "Analyst", "London",
        False, True, False, False, 3,
    ),
    (
        "Find Data Engineer jobs in Bristol based on my experience.",
        "Data Engineer", "Bristol",
        False, True, False, False, 5,
    ),
    (
        "Find AI Engineer jobs in London and compare them against my CV.",
        "AI Engineer", "London",
        False, True, False, False, 5,
    ),
    (
        "Find sponsored Data Analyst jobs in London and shortlist the top 2 based on my CV.",
        "Data Analyst", "London",
        True, True, False, False, 2,
    ),

    (
        "Find Data Analyst jobs in London and identify my skill gaps.",
        "Data Analyst", "London",
        False, True, True, False, 5,
    ),
    (
        "Find Machine Learning Engineer jobs in Bristol and analyse my skill gaps.",
        "Machine Learning Engineer", "Bristol",
        False, True, True, False, 5,
    ),
    (
        "Find AI Engineer jobs in London and draft a cover letter for the best match.",
        "AI Engineer", "London",
        False, True, False, True, 5,
    ),
    (
        "Find sponsored Data Engineer jobs in Manchester and generate a cover letter.",
        "Data Engineer", "Manchester",
        True, True, False, True, 5,
    ),

    (
        "Find sponsored AI Engineer jobs in London, compare them against my CV, shortlist the top 3, identify skill gaps and draft a cover letter.",
        "AI Engineer", "London",
        True, True, True, True, 3,
    ),
    (
        "Find Data Analyst jobs in Bristol, compare them with my CV, shortlist the best 2 and identify skill gaps.",
        "Data Analyst", "Bristol",
        False, True, True, False, 2,
    ),
    (
        "Find sponsored Machine Learning Engineer jobs in Manchester, compare them against my CV, shortlist the top 5, identify my skill gaps and draft a cover letter for the best match.",
        "Machine Learning Engineer", "Manchester",
        True, True, True, True, 5,
    ),
]


def expected_steps(sponsor, cv, gaps, letter):
    steps = []

    if cv:
        steps.append("load_profile")

    steps.append("search_jobs")

    if sponsor:
        steps.append("verify_sponsorship")

    if cv:
        steps.append("rank_jobs")

    steps.append("shortlist_jobs")

    if gaps:
        steps.append("analyse_skill_gaps")

    if letter:
        steps.append("generate_cover_letter")

    return steps


async def main():
    correct = 0
    workflow_correct = 0
    complete_correct = 0
    errors = 0

    failures = []
    latencies = []

    print("\n===== PLANNER EVALUATION =====")

    for index, test in enumerate(TESTS, start=1):
        question, keyword, location, sponsor, cv, gaps, letter, size = test

        print(f"\nTest {index}/{len(TESTS)}")
        print(question)

        expected = {
            "keyword": keyword.casefold(),
            "location": location.casefold(),
            "sponsorship_required": sponsor,
            "compare_cv": cv,
            "analyse_skill_gaps": gaps,
            "generate_cover_letter": letter,
            "shortlist_size": size,
        }

        try:
            start = time.perf_counter()

            plan = await create_plan(question)
            steps = build_steps(plan)

            elapsed = (time.perf_counter() - start) * 1000
            latencies.append(elapsed)

            actual = plan.model_dump()

            actual["keyword"] = (
                actual["keyword"] or ""
            ).strip().casefold()

            actual["location"] = (
                actual["location"] or ""
            ).strip().casefold()

            expected_order = expected_steps(
                sponsor, cv, gaps, letter
            )

            plan_pass = actual == expected
            order_pass = steps == expected_order

            if plan_pass:
                correct += 1

            if order_pass:
                workflow_correct += 1

            if plan_pass and order_pass:
                complete_correct += 1
                print("PASS")

            else:
                differences = {
                    key: {
                        "expected": expected[key],
                        "actual": actual.get(key),
                    }
                    for key in expected
                    if expected[key] != actual.get(key)
                }

                failure = {
                    "question": question,
                    "differences": differences,
                }

                if not order_pass:
                    failure["expected_steps"] = expected_order
                    failure["actual_steps"] = steps

                failures.append(failure)

                print("FAIL")
                print(json.dumps(failure, indent=2))

        except Exception as exc:
            errors += 1
            print(f"ERROR: {exc}")

            failures.append({
                "question": question,
                "error": str(exc),
            })

    total = len(TESTS)

    latencies.sort()

    results = {
        "total": total,
        "correct_plans": correct,
        "correct_workflow_orders": workflow_correct,
        "fully_correct": complete_correct,
        "errors": errors,
        "plan_accuracy_percent": round(
            correct / total * 100, 2
        ),
        "workflow_order_accuracy_percent": round(
            workflow_correct / total * 100, 2
        ),
        "overall_accuracy_percent": round(
            complete_correct / total * 100, 2
        ),
        "median_latency_ms": (
            round(statistics.median(latencies), 2)
            if latencies else None
        ),
        "p95_latency_ms": (
            round(
                latencies[math.ceil(len(latencies) * 0.95) - 1],
                2,
            )
            if latencies else None
        ),
        "failures": failures,
    }

    print("\n===== PLANNER RESULTS =====")
    print(json.dumps(results, indent=4))


if __name__ == "__main__":
    asyncio.run(main())