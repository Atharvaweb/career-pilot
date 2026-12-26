from fastapi import FastAPI, HTTPException
from ollama import AsyncClient, ResponseError
from pydantic import BaseModel, Field
from typing import Literal


from backend.tools import search_jobs

app = FastAPI(title="CareerPilot API", version="0.1.0")

client = AsyncClient(host="http://localhost:11434")

MODEL = "llama3.2:3b"

SYSTEM_PROMPT = """
You are CareerPilot, a career assistant specialising in
early-career technology roles in the UK.

Help candidates evaluate opportunities, identify skill gaps,
prepare applications and practise technical interviews.

When recommending roles:

- Prioritise the candidate's demonstrated experience.
- Explain why each recommendation fits their background.
- Distinguish existing skills from skills they need to develop.
- Prefer realistic early-career opportunities.
- Avoid generic advice and unnecessary introductions.

Use clear Markdown formatting and concise UK English.

You have access to a job search tool called search_jobs.

When searching for vacancies:
- Use search_jobs when the user requests jobs in a specific city.
- If the city is missing, ask the user for their preferred location.
- Only recommend vacancies returned by the tool.
- Never invent companies, salaries or sponsorship information.
- If no vacancies are found, inform the user clearly.
- All available vacancies are demonstration data.
- You do not have access to live job listings.

Answer general career questions directly without using tools.

If information is missing, ask a relevant follow-up question.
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

    options = {
        "temperature": 0.1,
        "num_ctx": 2048,
        "num_predict": 600,
    }

    try:
        response = await client.chat(
            model=MODEL,
            messages=messages,
            tools=[search_jobs],
            options=options,
        )

        if not response.message.tool_calls:
            print("Direct response - no tool required")

            return ChatResponse(
                reply=response.message.content or
                "Could you rephrase your question?"
            )
        listings = []

        for call in response.message.tool_calls:

            if call.function.name != "search_jobs":
                raise HTTPException(
                    status_code=502,
                    detail="Unknown tool requested."
                )

            location = call.function.arguments.get("location")

            if not isinstance(location, str) or not location.strip():
                return ChatResponse(
                    reply="Which city would you like to search in?"
                )

            results = search_jobs(location.strip())

            print("Selected tool:", call.function.name)
            print("Location:", location)
            print("Jobs found:", len(results))

            listings.extend(results)

        if not listings:
            return ChatResponse(
                reply=(
                    "No matching vacancies were found in our "
                    "demo listings. Try another city."
                )
            )

        sections = ["**Demo listings only**"]

        for job in listings:
            sections.append(
                f"### {job['title']}\n\n"
                f"**Company:** {job['company']}\n\n"
                f"**Location:** {job['location']}\n\n"
                f"**Salary:** {job['salary']}\n\n"
                f"**Visa sponsorship:** {job['sponsorship']}"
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