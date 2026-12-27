from fastapi import FastAPI, HTTPException
from ollama import AsyncClient, ResponseError
from pydantic import BaseModel, Field
from typing import Literal


from backend.tools import search_live_jobs
from backend.hybrid_classifier import get_sponsorship_details

app = FastAPI(title="CareerPilot API", version="0.1.0")

client = AsyncClient(host="http://localhost:11434")

MODEL = "llama3.2:3b"

SYSTEM_PROMPT = """
You are CareerPilot, a career assistant specialising in
early-career technology roles in the UK.

Help candidates evaluate opportunities, identify skill gaps,
prepare applications and practise technical interviews.

You have access to a live job search tool called search_live_jobs.

When the user requests vacancies:
- Use search_live_jobs to retrieve current vacancies.
- Extract the job title or skill as the keyword.
- Extract the preferred location separately.
- Use an empty location if none is specified.
- Ask for clarification if the job type is missing.
- Keep keywords short and relevant.
- Never invent vacancies, salaries or sponsorship information.

Examples:
"Find machine learning jobs in London"
keyword = "Machine Learning", location = "London"

"Show me data analyst vacancies"
keyword = "Data Analyst", location = ""

For general career advice:
- Prioritise the candidate's demonstrated experience.
- Explain why recommendations fit their background.
- Distinguish existing skills from skills they need to develop.
- Avoid generic advice.

Use concise UK English and clear Markdown formatting.
"""


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=4
    )


class ChatResponse(BaseModel):
    reply: str


@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *[item.model_dump() for item in request.history],
        {"role": "user", "content": request.message},
    ]

    try:
        response = await client.chat(
            model=MODEL,
            messages=messages,
            tools=[search_live_jobs],
            options={
                "temperature": 0.1,
                "num_ctx": 2048,
                "num_predict": 600,
            },
        )

        if not response.message.tool_calls:
            return ChatResponse(
                reply=response.message.content or
                "Could you rephrase your question?"
            )

        listings = []

        for call in response.message.tool_calls:
            if call.function.name != "search_live_jobs":
                raise HTTPException(
                    status_code=502,
                    detail="Unknown tool requested."
                )

            arguments = call.function.arguments

            keyword = arguments.get("keyword")
            location = arguments.get("location", "")

            if not isinstance(keyword, str) or not keyword.strip():
                return ChatResponse(
                    reply="What type of role are you looking for?"
                )

            if not isinstance(location, str):
                return ChatResponse(
                    reply="Which location would you prefer?"
                )

            print("Selected tool:", call.function.name)
            print("Keyword:", keyword)
            print("Location:", location)

            results = await search_live_jobs(
                keyword=keyword.strip(),
                location=location.strip(),
            )

            print("Vacancies found:", len(results))

            listings.extend(results)

        if not listings:
            return ChatResponse(
                reply=(
                    "I couldn't find matching vacancies among the "
                    "employers searched. Try a broader keyword "
                    "or a different location."
                )
            )

        sections = [
            f"**Found {len(listings)} matching vacancies**"
        ]

        company_names = {
            "monzo": "Monzo",
            "cloudflare": "Cloudflare",
            "grafanalabs": "Grafana Labs",
        }

        sponsorship_labels = {
            "Offered": "🟢 Sponsorship offered",
            "Unavailable": "🔴 Sponsorship unavailable",
            "Conditional": "🟠 Conditional sponsorship",
            "Unconfirmed": "⚪ Sponsorship unconfirmed",
        }

        for job in listings[:5]:
            company = company_names.get(
                job["company"], job["company"]
            )

            sponsorship = await get_sponsorship_details(
                company=job["company"],
                job_id=job["id"],
            )

            status = sponsorship["status"]
            evidence = sponsorship["evidence"]

            print(
                f"{company} | {job['title']} | "
                f"{status} | {sponsorship['method']}"
            )

            label = sponsorship_labels[status]

            if sponsorship["method"] == "error":
                label = "⚪ Sponsorship check unavailable"

            section = (
                f"### {job['title']}\n\n"
                f"**Company:** {company}\n\n"
                f"**Location:** {job['location']}\n\n"
                f"**{label}**\n\n"
            )

            if evidence:
                section += f"> {evidence}\n\n"

            section += f"[View vacancy and apply]({job['url']})"

            sections.append(section)

        if len(listings) > 5:
            sections.append(
                "Showing the first 5 matching vacancies."
            )

        return ChatResponse(
            reply="\n\n---\n\n".join(sections)
        )

    except ConnectionError as exc:
        raise HTTPException(
            status_code=503,
            detail="Ollama is unavailable."
        ) from exc

    except ResponseError as exc:
        raise HTTPException(
            status_code=502,
            detail="The language model could not process the request."
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Job search is temporarily unavailable."
        ) from exc
