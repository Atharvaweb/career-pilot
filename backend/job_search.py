import httpx


def fetch_jobs(company: str) -> list[dict]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs"

    response = httpx.get(url, timeout=15)
    response.raise_for_status()

    return response.json()["jobs"]


def filter_jobs(jobs: list[dict], keywords: list[str]) -> list[dict]:
    matches = []

    for job in jobs:
        title = job["title"].casefold()

        if any(keyword.casefold() in title for keyword in keywords):
            matches.append(job)

    return matches

def filter_by_location(
    jobs: list[dict],
    location: str,
) -> list[dict]:

    location = location.strip().casefold()

    if not location:
        return jobs

    return [
        job
        for job in jobs
        if location in job["location"]["name"].casefold()
    ]

if __name__ == "__main__":
    jobs = fetch_jobs("monzo")

    keywords = [
        "AI Engineer",
        "Artificial Intelligence",
        "Machine Learning",
        "Data Scientist",
        "Data Analyst",
        "Data Engineer",
        "Analytics",
        "Business Intelligence",
        "Applied AI",
        "Automation",
        "LLM",
        "MLOps",
    ]

    matches = filter_jobs(jobs, keywords)

    london_jobs = filter_by_location(matches, "London")
    remote_jobs = filter_by_location(matches, "Remote (UK)")
    bristol_jobs = filter_by_location(matches, "Bristol")

    print("Total vacancies:", len(jobs))
    print("Keyword matches:", len(matches))
    print("London matches:", len(london_jobs))
    print("UK remote matches:", len(remote_jobs))
    print("Bristol matches:", len(bristol_jobs))

    for job in london_jobs:
        print()
        print("Title:", job["title"])
        print("Location:", job["location"]["name"])
        print("Apply:", job["absolute_url"])