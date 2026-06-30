# Semantic ATS Hackathon Submission

## Folder Architecture

```text
C:\Smthg
├── backend
│   ├── main.py
│   ├── requirements.txt
│   └── .env.example
├── frontend
│   ├── index.html
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── vite.config.js
│   └── src
│       ├── App.jsx
│       ├── main.jsx
│       └── style.css
└── README.md
```

## Backend Commands

```powershell
cd C:\Smthg\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Set `GROQ_API_KEY` in `.env`. The included `.env.example` points `DATA_DIR` at the challenge folder on `D:\stuffs\...`.

## Frontend Commands

```powershell
cd C:\Smthg\frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## API

- `GET /api/health`: checks loaded data, model names, and candidate count.
- `GET /api/job-description`: returns extracted DOCX job description text for the dashboard.
- `POST /api/rank-candidates`: retrieves top 5 candidates from FAISS and reranks them with Groq.
