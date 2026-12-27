import httpx
from backend.job_processing import get_location
from backend.async_job_search import concurrent_search
from backend.job_search import filter_by_location, filter_jobs


JOBS = [
    {
        "title": "Applied AI Engineer",
        "company": "Northstar Labs",
        "location": "London",
        "salary": "£50,000 - £65,000",
        "sponsorship": "Offered",
    },
    {
        "title": "Junior Machine Learning Engineer",
        "company": "Forma Intelligence",
        "location": "Bristol",
        "salary": "£40,000 - £48,000",
        "sponsorship": "Offered",
    },
    {
        "title": "AI Automation Engineer",
        "company": "Orbit Systems",
        "location": "Manchester",
        "salary": "£45,000 - £55,000",
        "sponsorship": "Unconfirmed",
    },
]


def search_jobs(location: str) -> list[dict]:
    """Search demonstration job vacancies by UK city.

    Args:
        location: City where the user wants to find jobs.
    """
    city = location.strip().casefold()

    return [
        job for job in JOBS
        if job["location"].casefold() == city
    ]

async def search_live_jobs(
    keyword: str,
    location: str = "",
) -> list[dict]:
    """Search current employer vacancies by job title and location.

    Args:
        keyword: Job title or skill to search for.
        location: Preferred city or location.
    """

    async with httpx.AsyncClient(timeout=20) as client:
        results = await concurrent_search(client)

    if all(batch is None for batch in results):
        raise RuntimeError("All employer searches failed.")

    jobs = [
        job
        for batch in results
        if batch is not None
        for job in batch
    ]

    matches = filter_jobs(jobs, [keyword])

    if location.strip():
        matches = [
            job for job in matches
            if location.strip().casefold() in get_location(job).casefold()
        ]

    return [
        {
            "id": job["id"],
            "title": job["title"],
            "company": job["employer"],
            "location": get_location(job),
            "url": job["absolute_url"],
        }
        for job in matches
    ]