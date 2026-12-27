import asyncio

import httpx

from backend.async_job_search import concurrent_search
from backend.sponsorship import clean_description


async def main():
    async with httpx.AsyncClient(timeout=30) as client:
        results = await concurrent_search(client)

    for batch in results:
        if not batch:
            continue

        job = next(
            (
                item for item in batch
                if "data engineer" in item["title"].casefold()
            ),
            batch[0],
        )

        description = clean_description(
            job.get("content") or ""
        )

        print("\n" + "=" * 50)
        print("Company:", job["employer"])
        print("Title:", job["title"])
        print("Location:", job["location"])
        print("Offices:", job.get("offices"))
        print("Metadata:", job.get("metadata"))
        print("Description length:", len(description))
        print("Description preview:")
        print(description[:300])

        descriptions_available = sum(
            bool(item.get("content"))
            for item in batch
        )

        print(
            "Descriptions available:",
            descriptions_available,
            "/",
            len(batch),
        )


if __name__ == "__main__":
    asyncio.run(main())