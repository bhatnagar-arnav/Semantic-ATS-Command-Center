# 🚀 Semantic ATS Command Center

![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini_1.5_Flash-8E75B2?style=for-the-badge&logo=google&logoColor=white)

> **India Runs 2026 - Data & AI Challenge Submission**
> 
> An intelligent talent discovery and predictive ranking engine that moves beyond keyword matching. 

## 📋 Overview
Traditional ATS filters rely on basic keyword overlap, allowing candidates to "keyword stuff" their resumes while burying genuinely qualified talent. The **Semantic ATS Command Center** solves this using a dual-stage retrieval and reasoning pipeline. 

It evaluates intent, career trajectory, and behavioral signals (via Redrob data) to deliver a recruiter-grade shortlist.

## ✨ Key Features
* **Dual-Stage Ranking:** Utilizes an in-memory `FAISS` vector index for millisecond candidate retrieval, followed by deep LLM reasoning.
* **Contextual Understanding:** Replaces basic string matching with `SentenceTransformers` to match the *meaning* of the Job Description against candidate profiles.
* **Recruiter-Grade Justifications:** Google Gemini 1.5 Flash provides a 2-sentence reasoning block for every candidate, explaining exactly why they fit the role.
* **Compute Optimized:** Implements Batch Embedding (size 256) to process thousands of candidates rapidly without hitting API bottlenecks.

## 🏗️ System Architecture
*(📸 Add your Mermaid architecture diagram screenshot to the repo and link it here)*

* **Frontend:** React.js + Vite + Tailwind CSS
* **Backend:** FastAPI (Python)
* **Vector Database:** FAISS (Facebook AI Similarity Search)
* **AI Models:** `all-MiniLM-L6-v2` (Embeddings) & Google Gemini 1.5 Flash (Reranking)

## 🚀 Local Setup & Installation

### Prerequisites
* Python 3.11+
* Node.js 18+
* Gemini API Key

### Backend Setup
1. Navigate to the backend directory:
   ```bash
   cd backend