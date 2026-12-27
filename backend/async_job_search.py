import asyncio
from time import perf_counter

import httpx


COMPANIES = [
    "monzo",
    "cloudflare",
    "grafanalabs",
]


async def fetch_jobs(
    client: httpx.AsyncClient,
    company: str,
) -> list[dict] | None:

    url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs"

    try:
        response = await client.get(
    url,
    params={"content": "true"},
)
        response.raise_for_status()

        jobs = response.json()["jobs"]

        for job in jobs:
            job["employer"] = company

        return jobs

    except httpx.HTTPError as exc:
        print(f"Failed to fetch {company}: {exc}")
        return None


async def sequential_search(client: httpx.AsyncClient):
    results = []

    for company in COMPANIES:
        jobs = await fetch_jobs(client, company)
        results.append(jobs)

    return results


async def concurrent_search(client: httpx.AsyncClient):
    tasks = [
        fetch_jobs(client, company)
        for company in COMPANIES
    ]

    return await asyncio.gather(*tasks)


async def main():

    timings = {}

    for name, search in [
        ("Sequential", sequential_search),
        ("Concurrent", concurrent_search),
    ]:
        print(f"\n{name} search")
        print("-" * 30)

        async with httpx.AsyncClient(timeout=20) as client:
            start = perf_counter()
            results = await search(client)
            elapsed = perf_counter() - start

        total = 0

        for company, jobs in zip(COMPANIES, results):
            if jobs is None:
                print(f"{company}: unavailable")
                continue

            print(f"{company}: {len(jobs)} vacancies")
            total += len(jobs)

        print(f"Total vacancies: {total}")
        print(f"Time taken: {elapsed:.3f} seconds")

        if all(jobs is not None for jobs in results):
            timings[name] = elapsed

    if len(timings) == 2:
        speedup = timings["Sequential"] / timings["Concurrent"]
        print(f"\nSpeedup: {speedup:.2f}x")


if __name__ == "__main__":
    asyncio.run(main())