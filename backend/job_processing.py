import re

from backend.sponsorship import clean_description


UK_PATTERN = re.compile(
    r"\b(uk|united kingdom|great britain|england|scotland|"
    r"wales|northern ireland|london|manchester|birmingham|"
    r"bristol|cardiff|edinburgh|glasgow|leeds|liverpool|"
    r"nottingham|belfast|cambridge|oxford|sheffield|"
    r"newcastle|reading|bath|brighton)\b",
    re.IGNORECASE,
)

SENIOR_PATTERN = re.compile(
    r"\b(senior|sr|principal|staff|director|head|"
    r"manager|lead|vp|chief|distinguished)\b",
    re.IGNORECASE,
)


def get_location(job: dict) -> str:
    location = job["location"]["name"]

    for field in job.get("metadata") or []:
        if field.get("name") == "Job Posting Location":
            value = field.get("value")

            if isinstance(value, list) and value:
                return ", ".join(value)

            if isinstance(value, str) and value:
                return value

    if location.casefold() in {
        "hybrid", "in-office", "remote", "on-site"
    }:
        offices = job.get("offices") or []

        return ", ".join(
            office.get("location") or office["name"]
            for office in offices
        ) or location

    return location


def is_uk_job(job: dict) -> bool:
    location = get_location(job)
    return bool(UK_PATTERN.search(location))


def is_senior_job(job: dict) -> bool:
    return bool(SENIOR_PATTERN.search(job["title"]))


def extract_matching_skills(
    description: str,
    skills: list[str],
) -> list[str]:

    return [
        skill
        for skill in skills
        if re.search(
            rf"(?<!\w){re.escape(skill)}(?!\w)",
            description,
            re.IGNORECASE,
        )
    ]


def prepare_job(job: dict, skills: list[str]) -> dict:
    description = clean_description(
        job.get("content") or ""
    )

    matched_skills = extract_matching_skills(
        description,
        skills,
    )

    return {
        "title": job["title"],
        "company": job["employer"],
        "location": get_location(job),
        "description": description,
        "matched_skills": matched_skills,
        "url": job["absolute_url"],
    }