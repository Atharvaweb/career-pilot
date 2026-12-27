import asyncio
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from backend.database import get_profile
from backend.intent_router import classify_intent
from backend.recommendations import recommendations


class CareerState(TypedDict, total=False):
    question: str
    intent: str
    profile: dict | None
    jobs: list[dict]
    response: str


async def detect_intent(state: CareerState):
    intent = await classify_intent(state["question"])

    print("Detected intent:", intent)

    return {"intent": intent}


def route_request(state: CareerState):
    return state["intent"]


def load_profile(state: CareerState):
    print("Retrieving candidate profile...")

    saved = get_profile()

    return {
        "profile": saved["profile"] if saved else None
    }


def profile_summary(state: CareerState):
    profile = state.get("profile")

    if not profile:
        return {"response": "Please upload your CV first."}

    skills = ", ".join(profile["technical_skills"])

    experience = "\n".join(
        f"- {item['role']} at {item['company']}"
        for item in profile["experience"]
    )

    education = "\n".join(
        f"- {item['degree']} from {item['institution']}"
        for item in profile["education"]
    )

    return {
        "response": (
            f"**{profile['name']}**\n\n"
            f"**Education**\n{education}\n\n"
            f"**Experience**\n{experience}\n\n"
            f"**Technical skills**\n{skills}"
        )
    }


def load_jobs(state: CareerState):
    print("Retrieving recommendations...")

    data = recommendations()

    return {"jobs": data["jobs"]}


def filter_sponsorship(state: CareerState):
    print("Filtering sponsorship opportunities...")

    jobs = [
        job for job in state["jobs"]
        if job["status"] == "Offered"
    ]

    return {"jobs": jobs}


def format_jobs(state: CareerState):
    jobs = state.get("jobs", [])

    if not jobs:
        return {
            "response": "No matching cached vacancies found. "
                        "Try refreshing your recommendations."
        }

    sections = [
        f"**Found {len(jobs)} matching vacancies**"
    ]

    for job in jobs[:5]:
        sections.append(
            f"### {job['title']}\n\n"
            f"**Company:** {job['company']}\n\n"
            f"**Location:** {job['location']}\n\n"
            f"**Sponsorship:** {job['status']}\n\n"
            f"[View vacancy]({job['url']})"
        )

    return {"response": "\n\n---\n\n".join(sections)}


def general_response(state: CareerState):
    return {
        "response": "General conversation selected."
    }


def route_jobs(state: CareerState):
    if state["intent"] == "sponsored_jobs":
        return "filter"

    return "display"


workflow = StateGraph(CareerState)

workflow.add_node("detect_intent", detect_intent)
workflow.add_node("load_profile", load_profile)
workflow.add_node("profile_summary", profile_summary)
workflow.add_node("load_jobs", load_jobs)
workflow.add_node("filter_sponsorship", filter_sponsorship)
workflow.add_node("format_jobs", format_jobs)
workflow.add_node("general_response", general_response)

workflow.add_edge(START, "detect_intent")

workflow.add_conditional_edges(
    "detect_intent",
    route_request,
    {
        "sponsored_jobs": "load_jobs",
        "recommendations": "load_jobs",
        "profile_summary": "load_profile",
        "live_search": END,
        "general": "general_response",
    },
)

workflow.add_conditional_edges(
    "load_jobs",
    route_jobs,
    {
        "filter": "filter_sponsorship",
        "display": "format_jobs",
    },
)

workflow.add_edge("load_profile", "profile_summary")
workflow.add_edge("filter_sponsorship", "format_jobs")

workflow.add_edge("profile_summary", END)
workflow.add_edge("format_jobs", END)
workflow.add_edge("general_response", END)

agent = workflow.compile()


async def main():
    while True:
        question = input("\nYou: ").strip()

        if question.lower() in {"exit", "quit"}:
            break

        if not question:
            continue

        result = await agent.ainvoke({
            "question": question
        })

        print("\nCareerPilot:")
        print(result.get("response", "Live search selected."))


if __name__ == "__main__":
    asyncio.run(main())