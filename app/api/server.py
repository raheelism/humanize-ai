"""FastAPI server for the Humanizer system."""
import uuid
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.graphs.humanizer import humanize_text

app = FastAPI(
    title="Humanize AI",
    description="Transform AI-generated text into natural, human-sounding content",
    version="1.0.0"
)

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job storage (use Redis in production)
jobs = {}


class HumanizeRequest(BaseModel):
    text: str
    max_iterations: Optional[int] = 3


class HumanizeResponse(BaseModel):
    job_id: str
    status: str


class JobResult(BaseModel):
    job_id: str
    status: str
    original_text: Optional[str] = None
    humanized_text: Optional[str] = None
    iterations: Optional[int] = None
    final_score: Optional[int] = None
    error: Optional[str] = None


def run_humanization(job_id: str, text: str, max_iterations: int = 4):
    """Background task to run humanization."""
    try:
        jobs[job_id]["status"] = "processing"
        result = humanize_text(text, max_iterations=max_iterations)
        jobs[job_id].update({
            "status": "completed",
            "original_text": result["original_text"],
            "humanized_text": result["humanized_text"],
            "iterations": result["iterations"],
            "final_ai_score": result.get("final_ai_score", 0),
            "final_quality_score": result.get("final_quality_score", 0),
            "passed": result.get("passed", False),
            "history": result.get("history", []),
            # Structure preservation info
            "original_paragraph_count": result.get("original_paragraph_count", 0),
            "final_paragraph_count": result.get("final_paragraph_count", 0),
            "structure_preserved": result.get("structure_preserved", False),
            # Token usage and cost
            "total_input_tokens": result.get("total_input_tokens", 0),
            "total_output_tokens": result.get("total_output_tokens", 0),
            "total_tokens": result.get("total_tokens", 0),
            "token_usage": result.get("token_usage", []),
            "estimated_cost_usd": result.get("estimated_cost_usd", 0)
        })
    except Exception as e:
        jobs[job_id].update({
            "status": "failed",
            "error": str(e)
        })


@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the main page."""
    return FileResponse("app/static/index.html")


@app.post("/api/humanize", response_model=HumanizeResponse)
async def humanize(request: HumanizeRequest, background_tasks: BackgroundTasks):
    """Submit text for humanization."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    
    if len(request.text) > 50000:
        raise HTTPException(status_code=400, detail="Text too long (max 50000 chars)")
    
    job_id = str(uuid.uuid4())[:8]
    jobs[job_id] = {
        "status": "queued",
        "created_at": datetime.now().isoformat()
    }
    
    background_tasks.add_task(run_humanization, job_id, request.text, request.max_iterations or 4)
    
    return HumanizeResponse(job_id=job_id, status="queued")


@app.post("/api/humanize/sync")
async def humanize_sync(request: HumanizeRequest):
    """Synchronous humanization (blocks until complete)."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    
    try:
        result = humanize_text(request.text, max_iterations=request.max_iterations or 4)
        return {
            "status": "completed",
            "original_text": result["original_text"],
            "humanized_text": result["humanized_text"],
            "iterations": result["iterations"],
            "final_score": result.get("final_ai_score", 0),  # AI artifact score
            "quality_score": result.get("final_quality_score", 0),  # Quality score
            "passed": result.get("passed", False),
            "history": result.get("history", []),
            # Structure preservation info
            "original_paragraph_count": result.get("original_paragraph_count", 0),
            "final_paragraph_count": result.get("final_paragraph_count", 0),
            "structure_preserved": result.get("structure_preserved", False),
            # Token usage and cost
            "total_input_tokens": result.get("total_input_tokens", 0),
            "total_output_tokens": result.get("total_output_tokens", 0),
            "total_tokens": result.get("total_tokens", 0),
            "token_usage": result.get("token_usage", []),
            "estimated_cost_usd": result.get("estimated_cost_usd", 0)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/result/{job_id}")
async def get_result(job_id: str):
    """Get humanization result."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    return {
        "job_id": job_id,
        **job
    }


@app.get("/api/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "service": "humanize-ai"}


# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")
