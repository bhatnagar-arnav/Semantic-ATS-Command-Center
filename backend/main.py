import json
import os
import re
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR.parent / "data")).resolve()

CANDIDATES_JSON = DATA_DIR / "candidates.json"
CANDIDATES_JSONL = DATA_DIR / "candidates.jsonl"
JOB_DESCRIPTION_PATH = DATA_DIR / "job_description.docx"
REDROB_SIGNALS_PATH = DATA_DIR / "redrob_signals_doc.docx"

EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
TOP_K = int(os.getenv("TOP_K", "5"))
EMBED_BATCH_SIZE = int(os.getenv("EMBED_BATCH_SIZE", "128"))

app = FastAPI(title="Semantic ATS", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RankResponse(BaseModel):
    Candidate_ID: str
    Score: int
    Recruiter_Justification: str
    Name: str | None = None
    Current_Role: str | None = None
    Current_Company: str | None = None
    Location: str | None = None
    Retrieval_Score: float | None = None


class AppState:
    candidates: list[dict[str, Any]] = []
    candidate_texts: list[str] = []
    candidate_lookup: dict[str, dict[str, Any]] = {}
    retrieval_scores: dict[str, float] = {}
    embedding_model: SentenceTransformer | None = None
    faiss_index: faiss.IndexFlatIP | None = None
    job_description_text: str = ""
    redrob_signals_text: str = ""


state = AppState()


def extract_docx_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing DOCX file: {path}")

    document = Document(path)
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]

    table_text: list[str] = []
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                table_text.append(" | ".join(cells))

    return "\n".join(paragraphs + table_text).strip()


def load_candidates() -> list[dict[str, Any]]:
    if CANDIDATES_JSONL.exists():
        candidates: list[dict[str, Any]] = []
        with CANDIDATES_JSONL.open("r", encoding="utf-8") as file:
            for line_number, line in enumerate(file, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    candidates.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSON on line {line_number} of {CANDIDATES_JSONL}") from exc
        return candidates

    if CANDIDATES_JSON.exists():
        with CANDIDATES_JSON.open("r", encoding="utf-8") as file:
            payload = json.load(file)
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict) and isinstance(payload.get("candidates"), list):
            return payload["candidates"]
        raise ValueError("candidates.json must be a list or contain a top-level 'candidates' list.")

    raise FileNotFoundError(f"Missing candidate file. Expected {CANDIDATES_JSONL} or {CANDIDATES_JSON}")


def _join(items: list[str]) -> str:
    return "; ".join(item for item in items if item)


def candidate_to_text(candidate: dict[str, Any]) -> str:
    profile = candidate.get("profile", {})
    redrob = candidate.get("redrob_signals", {})

    skills = [
        f"{skill.get('name')} ({skill.get('proficiency')}, {skill.get('duration_months', 0)} months)"
        for skill in candidate.get("skills", [])
        if skill.get("name")
    ]
    career = [
        (
            f"{job.get('title')} at {job.get('company')} in {job.get('industry')} "
            f"for {job.get('duration_months')} months. {job.get('description')}"
        )
        for job in candidate.get("career_history", [])
    ]
    education = [
        (
            f"{edu.get('degree')} in {edu.get('field_of_study')} from {edu.get('institution')} "
            f"({edu.get('tier', 'unknown')})"
        )
        for edu in candidate.get("education", [])
    ]
    certifications = [
        f"{cert.get('name')} from {cert.get('issuer')} ({cert.get('year')})"
        for cert in candidate.get("certifications", [])
    ]
    languages = [
        f"{lang.get('language')} ({lang.get('proficiency')})"
        for lang in candidate.get("languages", [])
    ]
    assessments = redrob.get("skill_assessment_scores") or {}
    assessment_text = ", ".join(f"{skill}: {score}" for skill, score in assessments.items())
    salary = redrob.get("expected_salary_range_inr_lpa") or {}

    return "\n".join(
        [
            f"Candidate ID: {candidate.get('candidate_id')}",
            f"Name: {profile.get('anonymized_name')}",
            f"Headline: {profile.get('headline')}",
            f"Summary: {profile.get('summary')}",
            f"Current role: {profile.get('current_title')} at {profile.get('current_company')}",
            f"Industry: {profile.get('current_industry')}",
            f"Experience: {profile.get('years_of_experience')} years",
            f"Location: {profile.get('location')}, {profile.get('country')}",
            f"Skills: {_join(skills)}",
            f"Career history: {_join(career)}",
            f"Education: {_join(education)}",
            f"Certifications: {_join(certifications)}",
            f"Languages: {_join(languages)}",
            (
                "Redrob signals: "
                f"profile completeness {redrob.get('profile_completeness_score')}, "
                f"open to work {redrob.get('open_to_work_flag')}, "
                f"last active {redrob.get('last_active_date')}, "
                f"response rate {redrob.get('recruiter_response_rate')}, "
                f"avg response hours {redrob.get('avg_response_time_hours')}, "
                f"github activity {redrob.get('github_activity_score')}, "
                f"notice period {redrob.get('notice_period_days')} days, "
                f"preferred work mode {redrob.get('preferred_work_mode')}, "
                f"willing to relocate {redrob.get('willing_to_relocate')}, "
                f"salary expectation INR LPA {salary.get('min')}-{salary.get('max')}, "
                f"interview completion {redrob.get('interview_completion_rate')}, "
                f"offer acceptance {redrob.get('offer_acceptance_rate')}, "
                f"assessments {assessment_text}"
            ),
        ]
    )


def candidate_summary(candidate: dict[str, Any]) -> dict[str, Any]:
    profile = candidate.get("profile", {})
    return {
        "Candidate_ID": candidate.get("candidate_id"),
        "Name": profile.get("anonymized_name"),
        "Current_Role": profile.get("current_title") or profile.get("headline"),
        "Current_Company": profile.get("current_company"),
        "Location": ", ".join(
            part for part in [profile.get("location"), profile.get("country")] if part
        ),
        "Years_Experience": profile.get("years_of_experience"),
        "Headline": profile.get("headline"),
        "Skills": [skill.get("name") for skill in candidate.get("skills", [])[:12] if skill.get("name")],
        "Profile_Text": candidate_to_text(candidate),
    }


def build_faiss_index() -> None:
    if not state.candidates:
        raise RuntimeError("No candidates loaded.")

    embeddings: list[np.ndarray] = []
    for start in range(0, len(state.candidate_texts), EMBED_BATCH_SIZE):
        batch = state.candidate_texts[start : start + EMBED_BATCH_SIZE]
        batch_embeddings = state.embedding_model.encode(
            batch,
            batch_size=EMBED_BATCH_SIZE,
            convert_to_numpy=True,
            show_progress_bar=True,
            normalize_embeddings=True,
        )
        embeddings.append(batch_embeddings.astype("float32"))

    matrix = np.vstack(embeddings)
    index = faiss.IndexFlatIP(matrix.shape[1])
    index.add(matrix)
    state.faiss_index = index


def retrieve_top_candidates(job_description: str, top_k: int = TOP_K) -> list[dict[str, Any]]:
    if state.embedding_model is None or state.faiss_index is None:
        raise RuntimeError("Vector index is not initialized.")

    query_vector = state.embedding_model.encode(
        [job_description],
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")

    scores, indices = state.faiss_index.search(query_vector, min(top_k, len(state.candidates)))
    results: list[dict[str, Any]] = []
    state.retrieval_scores = {}

    for score, index in zip(scores[0], indices[0]):
        if index < 0:
            continue
        candidate = state.candidates[int(index)]
        candidate_id = candidate.get("candidate_id")
        state.retrieval_scores[candidate_id] = float(score)
        results.append(candidate)

    return results


def build_rerank_prompt(top_candidates: list[dict[str, Any]]) -> str:
    candidate_payload = [candidate_summary(candidate) for candidate in top_candidates]

    return f"""
You are a world-class technical recruiter and talent intelligence analyst.

Your task:
Score each candidate from 0 to 100 for fit against the job description. Look beyond keyword overlap. Weigh technical depth, role trajectory, domain fit, seniority, execution evidence, communication signals, availability, salary/work-mode alignment, and the behavioral/soft-skill guidance from the Redrob signals document.

Job description:
{state.job_description_text}

Redrob behavioral and soft-skill signal guidance:
{state.redrob_signals_text}

Top candidates retrieved by semantic search:
{json.dumps(candidate_payload, ensure_ascii=False, indent=2)}

Return only a strict JSON array. Do not include markdown, prose, comments, or code fences.
Each array item must have exactly these keys:
- Candidate_ID: string
- Score: integer from 0 to 100
- Recruiter_Justification: exactly 2 sentences

Sort the array from highest Score to lowest Score.
""".strip()


def extract_json_array(raw_text: str) -> list[dict[str, Any]]:
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()

    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\[[\s\S]*\]", cleaned)
        if not match:
            raise
        payload = json.loads(match.group(0))

    if not isinstance(payload, list):
        raise ValueError("Groq response was not a JSON array.")
    return payload


def rerank_with_gemini(top_candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # The client automatically picks up GEMINI_API_KEY from your .env
    client = genai.Client()
    
    prompt = build_rerank_prompt(top_candidates)
    
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config={
                "temperature": 0.15,
                "system_instruction": "You return valid JSON only. Never wrap output in markdown code fences."
            }
        )
        raw = response.text or "[]"
    except Exception as e:
        print(f"Gemini API Error: {e}")
        raw = "[]"

    parsed = extract_json_array(raw)

    candidate_by_id = {candidate.get("candidate_id"): candidate for candidate in top_candidates}
    enriched: list[dict[str, Any]] = []

    for item in parsed:
        candidate_id = item.get("Candidate_ID")
        if candidate_id not in candidate_by_id:
            continue

        profile = candidate_by_id[candidate_id].get("profile", {})
        enriched.append(
            {
                "Candidate_ID": candidate_id,
                "Score": max(0, min(100, int(item.get("Score", 0)))),
                "Recruiter_Justification": str(item.get("Recruiter_Justification", "")).strip(),
                "Name": profile.get("anonymized_name"),
                "Current_Role": profile.get("current_title") or profile.get("headline"),
                "Current_Company": profile.get("current_company"),
                "Location": ", ".join(
                    part for part in [profile.get("location"), profile.get("country")] if part
                ),
                "Retrieval_Score": state.retrieval_scores.get(candidate_id),
            }
        )

    return sorted(enriched, key=lambda row: row["Score"], reverse=True)

@app.on_event("startup")
def startup() -> None:
    state.job_description_text = extract_docx_text(JOB_DESCRIPTION_PATH)
    state.redrob_signals_text = extract_docx_text(REDROB_SIGNALS_PATH)
    state.candidates = load_candidates()[:2000]
    state.candidate_texts = [candidate_to_text(candidate) for candidate in state.candidates]
    state.candidate_lookup = {candidate.get("candidate_id"): candidate for candidate in state.candidates}
    state.embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    build_faiss_index()


@app.get("/api/health")
def health() -> dict[str, Any]:
  return {
        "status": "ok",
        "data_dir": str(DATA_DIR),
        "candidate_count": len(state.candidates),
        "embedding_model": EMBEDDING_MODEL_NAME,
        "gemini_model": GEMINI_MODEL,
    }

@app.get("/api/job-description")
def job_description() -> dict[str, str]:
    return {"job_description": state.job_description_text}


@app.post("/api/rank-candidates", response_model=list[RankResponse])
def rank_candidates() -> list[dict[str, Any]]:
    try:
        state.job_description_text = extract_docx_text(JOB_DESCRIPTION_PATH)
        state.redrob_signals_text = extract_docx_text(REDROB_SIGNALS_PATH)
        top_candidates = retrieve_top_candidates(state.job_description_text)
        return rerank_with_gemini(top_candidates)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
