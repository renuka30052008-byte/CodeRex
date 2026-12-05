# CodeRex
**From Vague Requests to Clear Project Briefs.**

Paste a client request and CodeRex returns: the original request with highlighted source phrases, **Confirmed** (green), **Unclear** (yellow) and **Missing** (red) findings, vague-word warnings, an editable project brief, a deliverables checklist and prioritised client questions. Results include selectable interactive 3D bar, donut and line charts.

**It never invents requirements.** Confirmed/Unclear findings are literal quotes from the request (with offsets). Anything absent is Missing and appears in the brief as "To be confirmed". If analysis fails, you get an error message, never made-up results. The local rule-based analyzer always runs; if `OPENAI_API_KEY` is configured, OpenAI also provides a concise summary and optional clarification questions.

## Project structure
```
backend/   FastAPI app (main.py) + rule-based NLP analyzer (analyzer.py)
frontend/  React + Vite UI (src/App.jsx, src/styles.css)
```

## Run locally
Requirements: Python 3.10+, Node 18+.

**1. Backend**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Check http://localhost:8000/api/health and the API docs at http://localhost:8000/docs.

**2. Frontend** (new terminal)
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. Each click on **Try a sample** cycles to a different example.

**Optional OpenAI integration:** set the API key only in the backend environment, never in the frontend or source code. For PowerShell, before starting Uvicorn:
```powershell
$env:OPENAI_API_KEY = "your-key"
$env:OPENAI_MODEL = "gpt-4o-mini" # optional
```
When configured, the submitted request text and rule-based findings are sent to OpenAI. Without a key, analysis remains local and rule-based.

## Configuration
| Variable | Where | Default | Purpose |
|---|---|---|---|
| `VITE_API_URL` | frontend | `http://localhost:8000` | Backend base URL |
| `CORS_ORIGINS` | backend | `http://localhost:5173` | Comma-separated allowed frontend origins |
| `OPENAI_API_KEY` | backend | unset | Enables OpenAI-assisted summaries and questions |
| `OPENAI_MODEL` | backend | `gpt-4o-mini` | OpenAI chat-completions model |

## API
`POST /api/analyze` with `{"text": "..."}` (30 to 8,000 characters) returns JSON:
`original`, `findings[]` (`status`, `category`, `quote`, `start`, `end`, `note`), `vague[]`, `brief`, `checklist[]`, `questions[]` (`priority`, `text`), and `ai` (`enabled`, `model`, `summary`, `suggestions[]`).
Errors return `{"detail": "..."}` with status 422 (validation), 500 (local analysis failure), or 502 (OpenAI failure).

## How the analysis works
1. The request is split into clauses (sentences, commas, "and"/"with"/"but").
2. Each clause is matched against Deadline, Budget, Responsibility, Constraint, Feature and Deliverable patterns.
3. Clauses with hedges ("maybe", "ideally", "etc") become **Unclear**. Others become **Confirmed**.
4. Vague terms (modern, simple, ASAP, professional, ...) each add an Unclear finding with an explanation.
5. Checks for deliverables, features, deadline, budget, platform, audience, content, revisions, hosting and approvals produce **Missing** items.
6. The brief, checklist (confirmed items only) and questions are generated from those findings.
7. When configured, OpenAI receives the request plus rule-based findings and returns a summary and up to five optional clarification questions. OpenAI failures are shown as errors rather than silently replaced with made-up results.

To extend: edit `CATS`, `VAGUE`, `HEDGE` and `CHECKS` in `backend/analyzer.py`.

## Deploy
CodeRex is configured for a private GitHub repository with **Vercel** hosting the frontend and **Render** hosting the API.

1. Push the project to a private GitHub repository. `.env*`, `node_modules/`, and build output are ignored.
2. In Vercel, import the repository, set the Root Directory to `frontend`, and deploy it as a Vite app.
3. In Render, create a Blueprint from the same repository. Render reads [`render.yaml`](./render.yaml); set `CORS_ORIGINS` to the production Vercel origin, such as `https://your-project.vercel.app` (no trailing slash). The blueprint uses Render's free plan, which may spin down when idle.
4. Copy the Render service URL and set Vercel's `VITE_API_URL` to that URL (no trailing slash), then redeploy the frontend.
5. Verify the backend at `<render-url>/api/health` and test analysis on the public Vercel site.

`OPENAI_API_KEY` is optional and should be configured only as a secret environment variable in Render, never committed to the repository. Without it, the rule-based analyzer remains available.

## Git
```bash
git init && git add . && git commit -m "BriefReady MVP"
git remote add origin <your-github-repo-url> && git push -u origin main
```

## Known limits
Rule-based analysis is English-oriented, and clause splitting is simple, so very long or unusual sentences may be split imperfectly. OpenAI assistance is optional and depends on a valid API key, account access and network connectivity. CodeRex does not currently save analysis history.
