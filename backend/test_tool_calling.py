import json

from ollama import chat

from backend.tools import search_jobs


messages = [
    {
        "role": "system",
        "content": (
            "You are a UK career assistant. "
            "Use search_jobs when the user requests vacancies "
            "in a specific city. "
            "Only recommend jobs returned by the tool. "
            "Never invent vacancies or salaries. "
            "Clearly identify these as demonstration listings. "
            "If no jobs are found, say so."
        ),
    },
    {
        "role": "user",
        "content": "Can you find me some jobs in London?",
    },
]

response = chat(
    model="llama3.2:3b",
    messages=messages,
    tools=[search_jobs],
    options={"temperature": 0, "num_ctx": 2048},
)

messages.append(response.message)

if response.message.tool_calls:
    for call in response.message.tool_calls:

        print("\nSelected tool:", call.function.name)
        print("Arguments:", call.function.arguments)

        if call.function.name != "search_jobs":
            raise ValueError("Unknown tool requested")

        location = call.function.arguments.get("location")

        if not isinstance(location, str) or not location.strip():
            raise ValueError("Invalid location")

        results = search_jobs(location)

        print("\nTool results:")
        print(results)

        messages.append({
            "role": "tool",
            "tool_name": call.function.name,
            "content": json.dumps(results, ensure_ascii=False),
        })

    final_response = chat(
        model="llama3.2:3b",
        messages=messages,
        options={"temperature": 0, "num_ctx": 2048},
    )

    print("\nFinal AI response:")
    print(final_response.message.content)

else:
    print(response.message.content)