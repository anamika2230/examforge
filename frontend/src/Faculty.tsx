import { useCallback, useEffect, useState } from "react";
import { api, type Q, type Quiz } from "./api";

const BADGES = [
  ["source_grounded", "Grounded"], ["answer_verified", "Answer verified"],
  ["distractors_checked", "Distractors checked"], ["faculty_reviewed", "Faculty reviewed"],
] as const;
const DIFF: Record<string, string> = { easy: "bg-emerald-100 text-emerald-700", medium: "bg-amber-100 text-amber-700", hard: "bg-rose-100 text-rose-700" };

export function Spinner() {
  return <span className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-indigo-200 border-t-indigo-600" />;
}

function QuestionCard({ q, i, onChange }: { q: Q; i: number; onChange: (q: Q) => void }) {
  const [editing, setEditing] = useState(false);
  const [stem, setStem] = useState(q.stem);
  const [opts, setOpts] = useState(q.options);
  const [ans, setAns] = useState(q.answer_index ?? 0);
  const [showEv, setShowEv] = useState(false);
  const act = (a: string) => api.review(q.id, a).then(onChange);
  const save = () => api.edit(q.id, { stem, options: opts, answer_index: ans }).then((n) => { onChange(n); setEditing(false); });
  const ring = q.review_status === "approved" ? "border-emerald-400 bg-emerald-50/40" : q.review_status === "rejected" ? "border-rose-300 bg-rose-50/40 opacity-70" : "border-slate-200 bg-white";
  return (
    <div className={`rounded-xl border-2 p-4 shadow-sm ${ring}`}>
      <div className="mb-2 flex flex-wrap items-center gap-1.5 text-xs">
        <span className="font-semibold text-slate-400">Q{i + 1}</span>
        <span className="pill bg-indigo-100 text-indigo-700">{q.topic}</span>
        <span className="pill bg-sky-100 text-sky-700">{q.bloom}</span>
        <span className={`pill ${DIFF[q.difficulty] ?? ""}`} title={q.difficulty_why}>{q.difficulty}</span>
        <span className="ml-auto flex gap-1">
          {BADGES.map(([k, label]) => (
            <span key={k} className={`pill ${q.badges?.[k] ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-500"}`}>{q.badges?.[k] ? "✓ " : ""}{label}</span>
          ))}
        </span>
      </div>
      {editing ? (
        <div className="space-y-2">
          <textarea className="input" value={stem} onChange={(e) => setStem(e.target.value)} />
          {opts.map((o, k) => (
            <div key={k} className="flex items-center gap-2">
              <input type="radio" checked={ans === k} onChange={() => setAns(k)} title="correct answer" />
              <input className="input" value={o} onChange={(e) => setOpts(opts.map((x, j) => (j === k ? e.target.value : x)))} />
            </div>
          ))}
          <button className="btn-primary" onClick={save}>Save changes</button>
        </div>
      ) : (
        <>
          <p className="text-base font-medium text-slate-900">{q.stem}</p>
          <ul className="mt-2 space-y-1">
            {q.options.map((o, k) => (
              <li key={k} className={`rounded-lg px-3 py-1.5 text-sm ${k === q.answer_index ? "bg-emerald-100 font-semibold text-emerald-800" : "bg-slate-50 text-slate-700"}`}>
                <b className="mr-2">{"ABCD"[k]}</b>{o}
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <button className="btn bg-emerald-600 !text-white hover:!bg-emerald-700" onClick={() => act("approve")}>Approve</button>
        <button className="btn" onClick={() => setEditing(!editing)}>{editing ? "Cancel" : "Edit"}</button>
        <button className="btn text-rose-600" onClick={() => act("reject")}>Reject</button>
        <button className="btn" onClick={() => act("revalidate")}>Re-validate</button>
        <button className="btn ml-auto" onClick={() => setShowEv(!showEv)}>{showEv ? "Hide" : "Show"} evidence</button>
      </div>
      {showEv && <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-slate-700"><b>Page {q.page}:</b> {q.evidence}</p>}
    </div>
  );
}

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section className="card">
      <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold text-slate-800">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-600 text-sm text-white">{n}</span>{title}
      </h2>
      {children}
    </section>
  );
}

export default function Faculty() {
  const [docs, setDocs] = useState<Awaited<ReturnType<typeof api.docs>>>([]);
  const [quizzes, setQuizzes] = useState<Awaited<ReturnType<typeof api.quizzes>>>([]);
  const [doc, setDoc] = useState(0);
  const [title, setTitle] = useState("Quiz 1");
  const [n, setN] = useState(10);
  const [open, setOpen] = useState<Quiz | null>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const load = useCallback(() => Promise.all([api.docs().then(setDocs), api.quizzes().then(setQuizzes)]), []);
  useEffect(() => { load(); }, [load]);

  const generating = open?.status === "generating";
  useEffect(() => {  // poll the open quiz while it is being generated, so questions appear live
    if (!generating || !open) return;
    const t = setInterval(() => { api.quiz(open.id).then(setOpen); load(); }, 2000);
    return () => clearInterval(t);
  }, [generating, open?.id, load]);

  const guard = async (label: string, p: () => Promise<unknown>) => {
    setBusy(label); setErr("");
    try { await p(); await load(); } catch (e) { setErr((e as Error).message); } finally { setBusy(""); }
  };
  const generate = () => guard("Starting…", async () => {
    const r = (await api.createQuiz(doc, title, n)) as { id: number };
    setOpen(await api.quiz(r.id));  // open immediately so the user sees progress
  });
  const approved = open?.questions.filter((q) => q.review_status === "approved").length ?? 0;

  return (
    <div className="space-y-5">
      {err && <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-700">⚠ {err}</div>}

      <Step n={1} title="Upload course material">
        <label className="flex cursor-pointer flex-col items-center rounded-xl border-2 border-dashed border-slate-300 p-6 text-slate-500 hover:border-indigo-400 hover:bg-indigo-50/40">
          <span className="text-2xl">📄</span><span>Click to choose a text-based PDF or .txt</span>
          <input type="file" hidden accept=".pdf,.txt" onChange={(e) => e.target.files?.[0] && guard("Uploading…", () => api.upload(e.target.files![0]))} />
        </label>
        <ul className="mt-2 flex flex-wrap gap-2 text-sm">
          {docs.map((d) => <li key={d.id} className="pill bg-slate-100 text-slate-700">{d.filename} · {d.chunks} chunks</li>)}
        </ul>
      </Step>

      <Step n={2} title="Generate a quiz">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm text-slate-600">Document
            <select className="input mt-1" value={doc} onChange={(e) => setDoc(+e.target.value)}>
              <option value={0}>Select…</option>
              {docs.map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
            </select></label>
          <label className="text-sm text-slate-600">Title
            <input className="input mt-1" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label className="text-sm text-slate-600">Questions
            <input className="input mt-1 w-24" type="number" min={1} max={50} value={n} onChange={(e) => setN(+e.target.value)} /></label>
          <button className="btn-primary" disabled={!doc || !!busy || generating} onClick={generate}>
            {busy ? <><Spinner /> {busy}</> : "Generate"}
          </button>
        </div>
      </Step>

      <Step n={3} title="Review & publish">
        {quizzes.length === 0 && !open && <p className="text-slate-500">No quizzes yet. Generate one above.</p>}
        <div className="flex flex-wrap gap-2">
          {quizzes.map((q) => (
            <button key={q.id} onClick={() => api.quiz(q.id).then(setOpen)}
              className={`btn ${open?.id === q.id ? "!border-indigo-500 !bg-indigo-50" : ""}`}>
              {q.title} <span className="pill bg-slate-200 text-slate-600">{q.status} · {q.approved}/{q.questions}</span>
            </button>
          ))}
        </div>
        {open && (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-100 p-3">
              <b className="text-slate-800">{open.title}</b>
              <span className="pill bg-white text-slate-600">{open.status}</span>
              <span className="text-sm text-slate-500">{approved}/{open.questions.length} approved</span>
              <span className="ml-auto flex flex-wrap gap-2">
                <button className="btn-primary" disabled={!approved || open.status === "final"}
                  onClick={() => guard("Publishing…", () => api.finalize(open.id).then(() => api.quiz(open.id).then(setOpen)))}>
                  {open.status === "final" ? "Published ✓" : "Publish to students"}
                </button>
                {["json", "csv", "pdf"].map((f) => (
                  <a key={f} className="btn" href={`/api/quizzes/${open.id}/export?fmt=${f}`}>⬇ {f.toUpperCase()}</a>
                ))}
              </span>
            </div>
            {generating && (
              <div className="flex items-center gap-3 rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-indigo-800">
                <Spinner /> Generating… {open.questions.length} of {n} questions so far. The first run loads the models (can take a minute).
              </div>
            )}
            {open.status === "failed" && <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-700">Generation failed. Check the backend log.</div>}
            {open.status === "review" && open.questions.length === 0 && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-800">No valid questions could be generated from this document. Try longer, text-rich material.</div>
            )}
            {open.questions.map((q, i) => (
              <QuestionCard key={q.id + (q.review_status ?? "") + q.stem} q={q} i={i}
                onChange={(nq) => setOpen({ ...open, questions: open.questions.map((x) => (x.id === nq.id ? nq : x)) })} />
            ))}
          </div>
        )}
      </Step>
    </div>
  );
}
