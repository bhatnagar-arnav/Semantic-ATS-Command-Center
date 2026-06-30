import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  Loader2,
  Radar,
  Sparkles,
  UsersRound,
} from "lucide-react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

function ScoreRing({ score }) {
  const normalized = Math.max(0, Math.min(100, Number(score) || 0));
  const style = {
    background: `conic-gradient(#2563eb ${normalized * 3.6}deg, #dbeafe 0deg)`,
  };

  return (
    <div className="relative grid h-24 w-24 shrink-0 place-items-center rounded-full" style={style}>
      <div className="grid h-20 w-20 place-items-center rounded-full bg-white shadow-inner">
        <div className="text-center">
          <div className="text-2xl font-bold tracking-tight text-slate-950">{normalized}</div>
          <div className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-400">match</div>
        </div>
      </div>
    </div>
  );
}

function CandidateCard({ candidate, rank }) {
  return (
    <article className="rounded-lg border border-slate-200 bg-white p-5 shadow-soft">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <div className="mb-3 flex items-center gap-3">
            <span className="grid h-8 w-8 place-items-center rounded-full bg-slate-950 text-sm font-bold text-white">
              {rank}
            </span>
            <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
              {candidate.Candidate_ID}
            </span>
          </div>

          <h3 className="text-xl font-bold tracking-tight text-slate-950">{candidate.Name || "Unknown candidate"}</h3>
          <p className="mt-1 text-sm font-medium text-slate-600">
            {candidate.Current_Role || "Role unavailable"}
            {candidate.Current_Company ? ` at ${candidate.Current_Company}` : ""}
          </p>
          {candidate.Location ? <p className="mt-1 text-sm text-slate-500">{candidate.Location}</p> : null}
        </div>

        <ScoreRing score={candidate.Score} />
      </div>

      <blockquote className="mt-5 rounded-lg border-l-4 border-blue-500 bg-slate-50 p-4 text-sm leading-6 text-slate-700">
        <Sparkles className="mb-2 h-4 w-4 text-blue-600" />
        {candidate.Recruiter_Justification}
      </blockquote>
    </article>
  );
}

function StatPill({ icon: Icon, label, value, tone = "blue" }) {
  const tones = {
    blue: "bg-blue-50 text-blue-700 ring-blue-100",
    green: "bg-emerald-50 text-emerald-700 ring-emerald-100",
    slate: "bg-slate-100 text-slate-700 ring-slate-200",
  };

  return (
    <div className={`flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold ring-1 ${tones[tone]}`}>
      <Icon className="h-4 w-4" />
      <span>{label}</span>
      <span className="text-slate-950">{value}</span>
    </div>
  );
}

export default function App() {
  const [jobDescription, setJobDescription] = useState("");
  const [results, setResults] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isBooting, setIsBooting] = useState(true);
  const [error, setError] = useState("");

  const sortedResults = useMemo(
    () => [...results].sort((a, b) => Number(b.Score || 0) - Number(a.Score || 0)),
    [results],
  );

  useEffect(() => {
    async function loadJobDescription() {
      try {
        setIsBooting(true);
        const response = await fetch(`${API_BASE_URL}/api/job-description`);
        if (!response.ok) {
          throw new Error("Backend is still indexing or unavailable.");
        }
        const payload = await response.json();
        setJobDescription(payload.job_description || "");
      } catch (err) {
        setError(err.message);
      } finally {
        setIsBooting(false);
      }
    }

    loadJobDescription();
  }, []);

  async function rankCandidates() {
    try {
      setIsLoading(true);
      setError("");
      const response = await fetch(`${API_BASE_URL}/api/rank-candidates`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });

      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || "Candidate ranking failed.");
      }

      setResults(await response.json());
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-[radial-gradient(circle_at_top_left,#dbeafe,transparent_32%),linear-gradient(180deg,#ffffff,#f8fafc_42%)]">
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-lg bg-slate-950 text-white">
              <BrainCircuit className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-slate-950">Semantic ATS Command Center</h1>
              <p className="text-sm text-slate-500">Local FAISS retrieval with Gemini-1.5-flash recruiter reranking</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <StatPill icon={CheckCircle2} label="API" value={isBooting ? "Indexing" : "Ready"} tone="green" />
            <StatPill icon={Radar} label="Vector DB" value="FAISS" />
            <StatPill icon={UsersRound} label="Shortlist" value="Top 5" tone="slate" />
          </div>
        </div>
      </header>

      <section className="mx-auto grid max-w-7xl gap-6 px-5 py-6 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-soft">
          <div className="mb-4 flex items-center justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-base font-bold text-slate-950">
                <BarChart3 className="h-5 w-5 text-blue-600" />
                Job Description
              </h2>
              <p className="mt-1 text-sm text-slate-500">Extracted from the challenge DOCX file.</p>
            </div>
          </div>

          <textarea
            value={isBooting ? "Loading job description and candidate index..." : jobDescription}
            readOnly
            className="h-[420px] w-full resize-none rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-700 outline-none focus:border-blue-300 focus:ring-4 focus:ring-blue-100"
          />

          {error ? (
            <div className="mt-4 flex gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              <AlertCircle className="h-5 w-5 shrink-0" />
              <span>{error}</span>
            </div>
          ) : null}

          <button
            onClick={rankCandidates}
            disabled={isLoading || isBooting}
            className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-bold text-white shadow-lg shadow-blue-600/20 transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-400 disabled:shadow-none"
          >
            {isLoading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Activity className="h-5 w-5" />}
            {isLoading ? "Analyzing semantic fit..." : "Analyze & Rank Candidates"}
          </button>
        </div>

        <div className="min-h-[560px]">
          <div className="mb-4 flex items-end justify-between gap-4">
            <div>
              <h2 className="text-base font-bold text-slate-950">Ranking Results Board</h2>
              <p className="mt-1 text-sm text-slate-500">LLM-scored shortlist sorted by recruiter match score.</p>
            </div>
            <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-600 ring-1 ring-slate-200">
              {sortedResults.length || 0} candidates
            </span>
          </div>

          {sortedResults.length === 0 ? (
            <div className="grid min-h-[500px] place-items-center rounded-lg border border-dashed border-slate-300 bg-white/70 p-8 text-center">
              <div>
                <div className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-blue-50 text-blue-600">
                  <UsersRound className="h-7 w-7" />
                </div>
                <h3 className="mt-4 text-lg font-bold text-slate-950">No ranked candidates yet</h3>
                <p className="mt-2 max-w-sm text-sm leading-6 text-slate-500">
                  Run the analysis to retrieve the strongest semantic matches and rerank them with recruiter-grade reasoning.
                </p>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {sortedResults.map((candidate, index) => (
                <CandidateCard key={candidate.Candidate_ID} candidate={candidate} rank={index + 1} />
              ))}
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
