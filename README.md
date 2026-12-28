# CareerPilot

A local job-search assistant for early-career technology roles in the UK. CareerPilot compares a candidate’s CV with live vacancies, shows the employer’s wording about visa sponsorship and drafts a cover letter for review.

**Python · FastAPI · LangGraph · Ollama · SQLite · React · TypeScript**

## Product tour

In this local run, CareerPilot ranked ten vacancies from two employers. One listing explicitly offered sponsorship. The figures below are snapshots from the demo and may change as vacancies close.

![CareerPilot dashboard showing the agent prompt, ten ranked roles and one explicit sponsorship match](docs/images/overview.png)

<details>
<summary><strong>Explore the workflow in five screenshots</strong></summary>

### 1. Filter the shortlist

Search by role, employer, skill or location. Select **Sponsorship offered** to narrow the list to explicit offers.

![Discover page with keyword and location filters, a sponsorship checkbox and ranked roles](docs/images/search.png)

### 2. Compare a vacancy with the CV

For this analyst role, the agent matched Python and SQL. It flagged Airflow and dbt for review because the extracted profile lacked evidence for them. A missing CV mention does not establish a missing skill.

![Data Analyst comparison showing matched requirements, possible gaps and the draft review control](docs/images/skills.png)

### 3. Review a draft

The analyst application is awaiting review. The second draft has been approved locally and can still be reopened for editing. The candidate records submission separately.

![Application tracker showing one draft and one approved letter with separate review and submission controls](docs/images/applications.png)

### 4. Schedule the next search

The daily refresh found the same ten links as the manual run, so it reported zero new matches.

![Automation schedule with completed daily and manual discovery runs](docs/images/discovery.png)

### 5. Check the activity history

The timeline brings draft edits, approvals and discovery runs together in chronological order, newest first.

![Activity timeline showing saved drafts, edits, approval and completed searches](docs/images/activity.png)

</details>

## Try a search

Upload a text-based PDF in **Documents**, check the extracted profile, then open **Assistant** and select **Run agent** with a request like this.

> Find Analyst jobs in London, compare them with my CV, shortlist the top 3, identify skill gaps and draft a cover letter for the best match.

The dashboard streams progress as the agent searches, ranks and reviews vacancies. A shortlist can contain fewer than three roles. Save a draft to **Applications** to edit, approve or decline it. Approval records a local decision. The candidate submits the application on the employer’s site.

## Architecture

```mermaid
flowchart TD
    UI["React workspace"] --> API["FastAPI"]
    API --> CV["PDF extraction and profile review"]
    API --> Chat["Chat intent router"]
    API --> Plan["Structured execution plan"]
    API --> Daily["Manual or daily refresh"]
    Plan --> Graph["LangGraph workflow"]
    Graph -->|Progress over SSE| UI
    Graph --> Search["Greenhouse job boards"]
    Daily --> Search
    Search --> Rank["BM25 and FAISS"]
    Rank --> Fusion["Reciprocal rank fusion"]
    Fusion --> Rerank["Cross-encoder reranking"]
    Search --> Visa["Sponsorship and evidence checks"]
    Graph --> Draft["Skills comparison and draft"]
    Chat --> Model["Local Ollama"]
    Plan --> Model
    Visa --> Model
    Draft --> Model
    CV --> DB[("SQLite")]
    Daily --> DB
    API -->|Applications and history| DB
```

The diagram shows component relationships. The planner selects which steps run for each request. A simple search can skip the CV, ranking and drafting steps.

### How ranking works

1. The recommendation worker fetches employer boards concurrently. The configured sources include Monzo, Cloudflare and Grafana Labs.
2. UK location and seniority filters narrow the dashboard candidate set. BM25 scores keyword overlap and FAISS retrieves similar MiniLM embeddings. Ranking text includes the job title and skills matched from the profile.
3. Reciprocal rank fusion combines the two rankings. A cross-encoder reranks up to 15 candidates for a dashboard shortlist of up to 10.
4. The scheduled refresh writes a cached shortlist to SQLite. **New** counts URLs absent from the previous shortlist, including roles that may have appeared in an older run.

The dashboard runs ranking in a short-lived CPU worker. Interactive searches follow a separate path and examine at most 15 vacancies per sponsorship or ranking step. Results depend on source coverage, ordering and the quality of extracted skills.

### Sponsorship decisions

| Label | Intended interpretation |
| --- | --- |
| Offered | The vacancy explicitly offers sponsorship. |
| Conditional | The employer describes eligibility requirements or a case-by-case decision. |
| Unavailable | The vacancy explicitly refuses sponsorship. |
| Unconfirmed | The text lacks clear vacancy-specific evidence. |

Rules filter unrelated sponsorship language before a local model handles ambiguous cases. The model selects an evidence line from the source. A sponsored-only workflow requires an Offered label and non-empty evidence. Check the original posting before relying on a label. A quoted sentence can still be misinterpreted.

## Run locally on Windows

Use Python 3.12, Node.js with npm, Git and Ollama. Run the commands from the repository root in PowerShell. The first run needs internet access for model downloads. Live searches contact employer job boards.

### 1. Install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm --prefix frontend ci
ollama list
ollama pull llama3.2:3b
```

Start Ollama if it is stopped. Check the model names configured in the backend and pull any additional models your configuration uses. The embedding and reranking models download separately on first use.

### 2. Start FastAPI

```powershell
.\.venv\Scripts\python.exe -m backend.database
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Open the [API documentation](http://127.0.0.1:8000/docs). Keep a single backend process running for daily discovery. The schedule follows the backend computer’s local time. A missed run can start later that same day.

### 3. Start the frontend in a second terminal

```powershell
npm --prefix frontend run dev
```

Open [CareerPilot](http://localhost:5173) or the local address printed by Vite. The development proxy forwards API requests to FastAPI. To check the production frontend build, run `npm --prefix frontend run build`.

## Evaluation

The initial regression run passed **91 of 100** scenarios. After changes to routing, sponsorship evidence checks, instruction filtering and planning, the same suite passed **100 of 100**. A separate first run on 20 fresh synthetic prompts passed **17 of 20**.

| Suite | Initial | After changes | Fresh prompts |
| --- | ---: | ---: | ---: |
| Intent routing | 29/30 | 30/30 | 9/10 |
| Sponsorship classification | 27/30 | 30/30 | 8/10 |
| Structured planning | 19/20 | 20/20 | — |
| Guardrails | 6/10 | 10/10 | — |
| Workflow integration | 10/10 | 10/10 | — |

The workflow tests run the planner and LangGraph with controlled vacancies and mocked dependencies including ranking, classification and drafting. The scores measure the specified behaviours. Retrieval relevance, cover letter accuracy and live end-to-end latency require separate evaluation.

The fresh prompts exposed three mistakes. A question about programming languages on a CV went to general chat. A sponsor licence and a reference to sponsoring exhibitions both received a Conditional label. Pattern-based filters can still miss unfamiliar wording or injected instructions.

### Reproduce the checks

Keep Ollama running. Each command prints its own summary, including individual failures where available.

```powershell
.\.venv\Scripts\python.exe -m backend.evaluate
.\.venv\Scripts\python.exe -m backend.evaluate_planner
.\.venv\Scripts\python.exe -m backend.evaluate_guardrails
.\.venv\Scripts\python.exe -m backend.evaluate_workflows
.\.venv\Scripts\python.exe -m backend.evaluate_holdout
```

On the development laptop, the final regression run recorded a sponsorship classification P95 of 11.15 seconds. A separate repeated-input test measured 26.47 seconds on the first request and under 0.4 ms on each of two cache hits. The in-memory cache holds up to 128 descriptions and resets on process restart. Model warm-up, hardware and cache state affect timings.

## Code guide

| Area | Entry points |
| --- | --- |
| API and chat | `backend/main.py`, `backend/intent_router.py`, `backend/career_agent.py` |
| Planning and execution | `backend/planner.py`, `backend/executor.py`, `backend/agent_stream.py` |
| Search and ranking | `backend/async_job_search.py`, `backend/job_matcher.py`, `backend/reranker.py` |
| Evidence checks | `backend/hybrid_classifier.py`, `backend/llm_classifier.py` |
| Profile and persistence | `backend/cv_analyser.py`, `backend/database.py`, `backend/applications.py` |
| Discovery and cache | `backend/discovery.py`, `backend/recommendations.py`, `backend/rank_worker.py` |
| Browser workspace | `frontend/src/App.tsx`, `frontend/src/pages/` |

## Local data and limitations

This project is designed for a single local user. Keep the services on localhost. Extracted CV details, applications, letters and activity can contain personal information. SQLite stores these locally, and browser storage holds bookmarks and preferences. Deleting a CV profile leaves tracked applications and browser data in place.

Use a fictional profile for public demos. Exclude CVs, local databases, credentials and private screenshots from version control. Review generated text for unsupported experience or qualifications before using it.
