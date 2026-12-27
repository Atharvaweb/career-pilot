import asyncio
import html
import re

import httpx
from bs4 import BeautifulSoup

async def fetch_job_details(company: str, job_id: int) -> dict:
    url = (
        "https://boards-api.greenhouse.io/v1/boards/"
        f"{company}/jobs/{job_id}"
    )

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(url)
        response.raise_for_status()

    return response.json()

def clean_description(content: str) -> str:
    decoded = html.unescape(content)

    soup = BeautifulSoup(decoded, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    for tag in soup.find_all("br"):
        tag.replace_with("\n")

    for tag in soup.find_all([
        "p", "li", "div", "h1", "h2", "h3", "h4"
    ]):
        tag.append("\n")

    text = soup.get_text()

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in text.splitlines()
    ]

    return "\n".join(line for line in lines if line)

def classify_sponsorship(description: str) -> dict:
    rules = {
        "Unavailable": [
            r"we cannot sponsor visas?",
            r"we are unable to offer visa sponsorship",
            r"visa sponsorship is not available",
            r"we do not offer visa sponsorship",
            r"we cannot provide visa sponsorship",
        ],
        "Conditional": [
            r"visa sponsorship may be available",
            r"sponsorship may be available",
            r"sponsorship is subject to",
            r"we can sponsor visas? (?:if|for|subject to)",
        ],
        "Offered": [
            r"we can sponsor visas?",
            r"we offer visa sponsorship",
            r"we provide visa sponsorship",
            r"visa sponsorship is available",
        ],
    }

    matches = []

    for line in description.splitlines():
        text = line.casefold().strip(" ✅✔️.!\t")

        for status, patterns in rules.items():
            for pattern in patterns:
                if status == "Offered":
                    matched = re.fullmatch(pattern, text)
                else:
                    matched = re.search(r"\b" + pattern + r"\b", text)

                if matched:
                    matches.append((status, line))
                    break

    statuses = {status for status, _ in matches}

    if len(statuses) == 1:
        return {
            "status": matches[0][0],
            "evidence": matches[0][1],
            "method": "regex",
        }

    return {
        "status": "Unconfirmed",
        "evidence": [line for _, line in matches] or None,
        "method": "regex",
    }

async def main():
    job = await fetch_job_details("monzo", 7996955)

    description = clean_description(job.get("content", ""))

    result = classify_sponsorship(description)

    print("\nJob title:", job["title"])
    print("Company:", job["company_name"])
    print("Location:", job["location"]["name"])

    print("\nSponsorship analysis")
    print("Status:", result["status"])
    print("Evidence:", result["evidence"])
    print("Method:", result["method"])


if __name__ == "__main__":
    asyncio.run(main())