import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ai_enrichment import AIAnalysisError, enrich_with_openai
from analyzer import analyze

app = FastAPI(title="CodeRex API")
origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


class AnalyzeRequest(BaseModel):
    text: str


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/analyze")
def run_analysis(req: AnalyzeRequest):
    text = req.text.strip()
    if len(text) < 30:
        raise HTTPException(422, "Request is too short. Paste at least 30 characters.")
    if len(text) > 8000:
        raise HTTPException(422, "Request is too long (max 8,000 characters).")
    try:
        result = analyze(text)
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if api_key:
            model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
            result["ai"] = {
                "enabled": True,
                "model": model,
                **enrich_with_openai(text, result["findings"], api_key, model),
            }
        else:
            result["ai"] = {
                "enabled": False,
                "model": None,
                "summary": "",
                "suggestions": [],
            }
        return result
    except AIAnalysisError as exc:
        raise HTTPException(502, str(exc)) from exc
    except Exception as exc:  # never return fabricated results
        raise HTTPException(500, f"Analysis failed: {exc}") from exc
