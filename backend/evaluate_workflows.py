import asyncio
import json
import time
import statistics
import math

from unittest.mock import patch, AsyncMock
from backend.executor import execute_plan, TOOLS


PROFILE = {
    "profile": {
        "name": "Test Candidate",
        "technical_skills": ["Python", "SQL"],
        "education": [],
        "experience": [],
        "projects": [],
    }
}


JOBS = [
    {
        "id": 1,
        "title": "Data Analyst",
        "company": "example_a",
        "location": "London",
        "url": "https://example.org/1",
    },
    {
        "id": 2,
        "title": "Data Analyst",
        "company": "example_b",
        "location": "London",
        "url": "https://example.org/2",
    },
    {
        "id": 3,
        "title": "Data Analyst",
        "company": "example_c",
        "location": "London",
        "url": "https://example.org/3",
    },
]


async def mock_sponsorship(company, job_id):
    if job_id == 1:
        return {
            "status": "Offered",
            "evidence": "We can sponsor visas.",
        }

    return {
        "status": "Unconfirmed",
        "evidence": None,
    }


async def mock_details(company, job_id):
    return {
        "content": "Python and SQL experience required."
    }


def mock_rank(profile, jobs):
    return sorted(
        jobs,
        key=lambda job: job["id"],
        reverse=True,
    )


TESTS = [
    (
        "Basic search",
        "Find Data Analyst jobs in London.",
        ["search_jobs", "shortlist_jobs"],
        [1, 2, 3],
    ),
    (
        "Shortlist limit",
        "Find Data Analyst jobs in London and shortlist the top 2.",
        ["search_jobs", "shortlist_jobs"],
        [1, 2],
    ),
    (
        "Sponsorship filtering",
        "Find sponsored Data Analyst jobs in London.",
        [
            "search_jobs",
            "verify_sponsorship",
            "shortlist_jobs",
        ],
        [1],
    ),
    (
        "CV matching",
        "Find Data Analyst jobs in London based on my CV.",
        [
            "load_profile",
            "search_jobs",
            "rank_jobs",
            "shortlist_jobs",
        ],
        [3, 2, 1],
    ),
    (
        "CV ranking and shortlist",
        "Find Data Analyst jobs in London and shortlist the best 2 based on my CV.",
        [
            "load_profile",
            "search_jobs",
            "rank_jobs",
            "shortlist_jobs",
        ],
        [3, 2],
    ),
    (
        "Sponsored CV matching",
        "Find sponsored Data Analyst jobs in London based on my CV.",
        [
            "load_profile",
            "search_jobs",
            "verify_sponsorship",
            "rank_jobs",
            "shortlist_jobs",
        ],
        [1],
    ),
    (
        "Skill gap analysis",
        "Find Data Analyst jobs in London and identify my skill gaps.",
        [
            "load_profile",
            "search_jobs",
            "rank_jobs",
            "shortlist_jobs",
            "analyse_skill_gaps",
        ],
        [3, 2, 1],
    ),
    (
        "Cover letter generation",
        "Find Data Analyst jobs in London and draft a cover letter for the best match.",
        [
            "load_profile",
            "search_jobs",
            "rank_jobs",
            "shortlist_jobs",
            "generate_cover_letter",
        ],
        [3, 2, 1],
    ),
    (
        "Complete workflow",
        "Find sponsored Data Analyst jobs in London, compare them against my CV, identify skill gaps and draft a cover letter.",
        [
            "load_profile",
            "search_jobs",
            "verify_sponsorship",
            "rank_jobs",
            "shortlist_jobs",
            "analyse_skill_gaps",
            "generate_cover_letter",
        ],
        [1],
    ),
    (
        "Empty search results",
        "Find Data Analyst jobs in London.",
        ["search_jobs", "shortlist_jobs"],
        [],
    ),
]


def track_node(name, function, executed):
    async def wrapper(state):
        executed.append(name)

        if asyncio.iscoroutinefunction(function):
            return await function(state)

        return function(state)

    return wrapper


async def main():
    passed = 0
    errors = 0
    failures = []
    latencies = []

    for index, test in enumerate(TESTS, start=1):
        name, question, expected_steps, expected_ids = test

        print(f"\n===== TEST {index}: {name} =====")

        executed = []

        tracked_tools = {
            key: track_node(key, function, executed)
            for key, function in TOOLS.items()
        }

        vacancies = (
            [] if name == "Empty search results"
            else [job.copy() for job in JOBS]
        )

        search = AsyncMock(return_value=vacancies)

        gaps = {
            "matched_required": ["Python", "SQL"],
            "missing_required": [],
            "missing_preferred": [],
        }

        try:
            with (
                patch.dict(TOOLS, tracked_tools),
                patch(
                    "backend.executor.get_profile",
                    return_value=PROFILE,
                ),
                patch(
                    "backend.executor.search_live_jobs",
                    new=search,
                ),
                patch(
                    "backend.executor.get_sponsorship_details",
                    new=mock_sponsorship,
                ),
                patch(
                    "backend.executor.fetch_job_details",
                    new=mock_details,
                ),
                patch(
                    "backend.executor.hybrid_rank",
                    new=mock_rank,
                ),
                patch(
                    "backend.executor.extract_requirements",
                    new=AsyncMock(return_value={}),
                ),
                patch(
                    "backend.executor.compare_skills",
                    return_value=gaps,
                ),
                patch(
                    "backend.executor.create_cover_letter",
                    new=AsyncMock(
                        return_value="Test cover letter"
                    ),
                ),
            ):
                start = time.perf_counter()

                result = await execute_plan(question)

                duration = (
                    time.perf_counter() - start
                ) * 1000

                latencies.append(duration)

            jobs = result.get("jobs", [])

            actual_ids = [
                job["id"] for job in jobs
            ]

            checks = {
                "no_error": not result.get("error"),
                "execution_order": executed == expected_steps,
                "correct_results": actual_ids == expected_ids,
                "search_called_once": search.await_count == 1,
            }

            if search.await_count == 1:
                arguments = search.await_args.kwargs

                checks["correct_keyword"] = (
                    arguments.get("keyword", "").casefold()
                    == "data analyst"
                )

                checks["correct_location"] = (
                    arguments.get("location", "").casefold()
                    == "london"
                )

            if "verify_sponsorship" in expected_steps:
                checks["sponsorship"] = all(
                    job.get("sponsorship") == "Offered"
                    and job.get("evidence")
                    for job in jobs
                )

            if "analyse_skill_gaps" in expected_steps:
                checks["skill_gaps"] = bool(jobs) and all(
                    job.get("skill_gap") == gaps
                    for job in jobs
                )

            if "generate_cover_letter" in expected_steps:
                checks["cover_letter"] = bool(jobs) and (
                    jobs[0].get("cover_letter")
                    == "Test cover letter"
                    and all(
                        "cover_letter" not in job
                        for job in jobs[1:]
                    )
                )

            if all(checks.values()):
                passed += 1
                print("PASS")

            else:
                print("FAIL")

                failures.append({
                    "test": name,
                    "failed_checks": [
                        key for key, value in checks.items()
                        if not value
                    ],
                    "expected_steps": expected_steps,
                    "actual_steps": executed,
                    "expected_ids": expected_ids,
                    "actual_ids": actual_ids,
                })

        except Exception as exc:
            errors += 1
            print(f"ERROR: {exc}")

            failures.append({
                "test": name,
                "error": str(exc),
            })

    latencies.sort()

    summary = {
        "total": len(TESTS),
        "passed": passed,
        "errors": errors,
        "accuracy_percent": round(
            passed / len(TESTS) * 100, 2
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

    print("\n===== WORKFLOW RESULTS =====")
    print(json.dumps(summary, indent=4))


if __name__ == "__main__":
    asyncio.run(main())