from typing import Literal
import re
from ollama import AsyncClient
from pydantic import BaseModel


class Intent(BaseModel):
    intent: Literal[
        "sponsored_jobs",
        "recommendations",
        "profile_summary",
        "live_search",
        "general",
    ]


client = AsyncClient(host="http://localhost:11434")

def rule_based_intent(question: str) -> str | None:
    text = question.casefold()

    if re.fullmatch(
        r"(?:summari[sz]e|describe|show|list|review|"
        r"tell me about)\s+my\s+"
        r"(?:(?:previous|past|technical|academic|personal)\s+)?"
        r"(?:projects?|education|qualifications?|"
        r"employment history|work experience|technical skills)"
        r"[.!?]*",
        text.strip(),
    ):
        return "profile_summary"

    search = re.search(
        r"\b(find|search|show|list|fetch|discover)\b",
        text,
    )

    vacancy = re.search(
        r"\b(jobs?|roles?|positions?|vacancies|openings?)\b",
        text,
    )

    sponsorship = re.search(
        r"\b(sponsor|sponsored|sponsorship|skilled worker)\b",
        text,
    )

    personalised = re.search(
        r"\b(my cv|my experience|my profile|my skills)\b",
        text,
    )

    matches = re.search(
        r"\bmy\s+(?:(?:top|best|recommended)\s+)?"
        r"(?:job\s+)?(?:matches|recommendations)\b",
        text,
    )

    fit = re.search(
        r"\b(?:match(?:es|ing)?|fits?|suits?|"
        r"recommend\w*|based on|align\w*)\b",
        text,
    )

    if matches or (
        vacancy and personalised and (search or fit)
    ):
        if sponsorship:
            return "sponsored_jobs"

        return "recommendations"

    if search and vacancy:
        if sponsorship:
            return "sponsored_jobs"

        return "live_search"

    return None
async def classify_intent(question: str) -> str:
    rule_intent = rule_based_intent(question)

    if rule_intent:
        print("Routing method: Rules")
        return rule_intent

    print("Routing method: LLM")
    instructions = """
    Classify the user's request into exactly one category.

    sponsored_jobs:
    Requests for vacancies offering visa sponsorship.

    recommendations:
    Requests for suitable jobs or career opportunities
    based on the candidate's profile.

    profile_summary:
    Questions about the candidate's education,
    employment, projects or technical skills.
    
    live_search:
    Requests to search for vacancies with a specific
    job title, keyword or location, without sponsorship
    requirements.

    Examples:
    Find Python developer jobs in London.
    Show me Data Analyst vacancies in Bristol.

    general:
    Other questions, explanations and career advice.

    Classify the request without answering it.
    """

    response = await client.chat(
        model="llama3.2:3b",
        messages=[
            {"role": "system", "content": instructions},
            {"role": "user", "content": question},
        ],
        format=Intent.model_json_schema(),
        options={
            "temperature": 0,
            "num_ctx": 2048,
            "num_predict": 60,
        },
    )

    result = Intent.model_validate_json(
        response.message.content or ""
    )

    return result.intent

if __name__ == "__main__":
    import asyncio

    async def main():
        questions = [
            "Find me jobs offering visa sponsorship.",
            "Which jobs match my experience?",
            "What technical skills do I have?",
            "Explain the difference between RAG and fine-tuning.",
            "Which companies are willing to sponsor my work visa?",
        ]

        for question in questions:
            intent = await classify_intent(question)

            print(f"\nQuestion: {question}")
            print(f"Intent: {intent}")

    asyncio.run(main())