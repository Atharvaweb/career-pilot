"""Expose the existing sequential CareerPilot graph as a POST event stream."""
import asyncio
import json
import logging
from contextlib import aclosing
from time import perf_counter

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.executor import TOOLS, build_workflow
from backend.planner import create_plan, build_steps

router = APIRouter(tags=["Agent"])
log = logging.getLogger(__name__)


class RunRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def public_job(job):
    # Do not send the CV or full employer description to the browser.
    fields = ("title", "company", "location", "url", "sponsorship", "evidence",
              "matched_skills", "skill_gap", "cover_letter")
    return {key: job[key] for key in fields if key in job}


async def events(question):
    current = "plan"
    start = perf_counter()
    yield {"kind": "start", "step": current}
    try:
        plan = await create_plan(question)
        if not (plan.keyword or "").strip():
            yield {"kind": "error", "message": "Include a job title in your search."}
            return
        steps = build_steps(plan)
        if not steps or any(step not in TOOLS for step in steps):
            yield {"kind": "error", "message": "The plan contains an unsupported step."}
            return
        graph = build_workflow(steps)
        yield {"kind": "done", "step": current, "seconds": round(perf_counter()-start, 2),
               "detail": f"{plan.keyword} · {plan.location or 'All locations'}"}
        jobs = []
        position = 0
        current = steps[position]
        start = perf_counter()
        yield {"kind": "start", "step": current}
        async for update in graph.astream({"plan": plan}, stream_mode="updates"):
            for node, change in update.items():
                if position >= len(steps) or node != steps[position]:
                    raise RuntimeError("Unexpected workflow order")
                if change.get("error"):
                    yield {"kind": "error", "message": change["error"]}
                    return
                detail = ""
                if "jobs" in change:
                    jobs = change["jobs"]
                    detail = f"{len(jobs)} " + ("role" if len(jobs) == 1 else "roles")
                    if node == "rank_jobs" and len(jobs) == 1:
                        detail = "One role · no comparison needed"
                    if node == "generate_cover_letter" and not (jobs and jobs[0].get("cover_letter","").strip()):
                        yield {"kind": "error", "message": "No draft returned. Try again."}
                        return
                yield {"kind": "done", "step": node, "detail": detail,
                       "seconds": round(perf_counter()-start, 2)}
                if "jobs" in change and not jobs:
                    reason = ("No explicit sponsorship found among the checked roles."
                              if node == "verify_sponsorship" else "No matches. Try a broader job title.")
                    yield {"kind": "result", "jobs": [], "message": reason}
                    return
                position += 1
                if position < len(steps):
                    current = steps[position]
                    start = perf_counter()
                    yield {"kind": "start", "step": current}
        if position != len(steps):
            raise RuntimeError("Incomplete workflow")
        yield {"kind": "result", "jobs": [public_job(j) for j in jobs]}
    except Exception:
        log.exception("Agent failed during %s", current)
        yield {"kind": "error", "message": "Run failed. Check the backend terminal for details."}


async def stream(question):
    # Keep the connection open while Ollama or the ranking models are busy.
    async with aclosing(events(question)) as source:
        task = None
        try:
            while True:
                task = asyncio.create_task(anext(source))
                while not (await asyncio.wait({task}, timeout=12))[0]:
                    yield ": waiting\n\n"
                try:
                    item = task.result()
                except StopAsyncIteration:
                    return
                yield "data: " + json.dumps(item) + "\n\n"
        finally:
            if task is not None:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


@router.post("/agent/stream")
async def run_agent(request: RunRequest):
    return StreamingResponse(stream(request.question.strip()), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
