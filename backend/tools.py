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