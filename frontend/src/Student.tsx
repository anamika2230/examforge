import { useEffect, useState } from "react";
import createPlotlyComponent from "react-plotly.js/factory";
import Plotly from "plotly.js-basic-dist-min";
import { api, type Gap, type Q, type Result } from "./api";

const Plot = createPlotlyComponent(Plotly);

function Mastery({ gaps }: { gaps: Gap[] }) {
  if (!gaps.length) return null;
  return (
    <Plot data={[{ type: "bar", x: gaps.map((g) => g.topic), y: gaps.map((g) => g.mastery), marker: { color: gaps.map((g) => (g.gap ? "#dc2626" : "#16a34a")) } }]}
      layout={{ title: { text: "Topic mastery (EMA); red = gap" }, yaxis: { range: [0, 1] }, height: 300, margin: { t: 40 } }} />
  );
}

export default function Student() {
  const [name, setName] = useState("student1");
  const [quizId, setQuizId] = useState(0);
  const [published, setPublished] = useState<{ id: number; title: string }[]>([]);
  const [qs, setQs] = useState<Q[]>([]);
  const [mode, setMode] = useState<"quiz" | "practice">("quiz");
  const [ans, setAns] = useState<Record<number, number>>({});
  const [res, setRes] = useState<Result | null>(null);
  const [gaps, setGaps] = useState<Gap[]>([]);
  const [err, setErr] = useState("");
  useEffect(() => { api.quizzes().then((l) => setPublished(l.filter((q) => q.status === "final"))); }, []);
  useEffect(() => { api.gaps(name).then(setGaps); }, [name, res]);
  const start = (m: "quiz" | "practice") => {
    setMode(m); setRes(null); setAns({}); setErr("");
    (m === "quiz" ? api.take(quizId).then((q) => q.questions) : api.practice(name)).then(setQs).catch((e) => setErr(e.message));
  };
  const submit = () => (mode === "quiz" ? api.submit(quizId, name, ans) : api.submitPractice(name, ans)).then(setRes).catch((e) => setErr(e.message));
  const graded = new Map(res?.results.map((r) => [r.question_id, r]));
  return (
    <div className="space-y-4">
      <div className="card flex flex-wrap items-center gap-2">
        <input className="input !w-40" value={name} onChange={(e) => setName(e.target.value)} />
        <select className="input !w-56" value={quizId} onChange={(e) => setQuizId(+e.target.value)}>
          <option value={0}>published quiz…</option>
          {published.map((q) => <option key={q.id} value={q.id}>{q.title}</option>)}
        </select>
        <button className="btn-primary" disabled={!quizId} onClick={() => start("quiz")}>Start quiz</button>
        <button className="btn" onClick={() => start("practice")}>Adaptive practice</button>
      </div>
      {err && <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-700">⚠ {err}</div>}
      {!qs.length && !err && <p className="text-slate-500">Pick a published quiz, or start adaptive practice (needs approved questions).</p>}
      {qs.map((q, n) => {
        const g = graded.get(q.id);
        return (
          <div key={q.id} className="card">
            <p className="font-medium">{n + 1}. {q.stem} <span className="text-xs text-gray-500">[{q.topic}]</span></p>
            {q.options.map((o, i) => (
              <label key={i} className={`block rounded-lg px-3 py-1.5 hover:bg-slate-50 ${g && i === g.answer_index ? "text-green-700 font-bold" : ""}`}>
                <input type="radio" name={`q${q.id}`} disabled={!!res} checked={ans[q.id] === i} onChange={() => setAns({ ...ans, [q.id]: i })} /> {o}
              </label>
            ))}
            {g && <p className={g.correct ? "text-green-700" : "text-red-600"}>{g.correct ? "Correct" : "Wrong"} — {g.explanation}</p>}
          </div>
        );
      })}
      {qs.length > 0 && !res && <button className="btn-primary" onClick={submit}>Submit</button>}
      {res && <div className="card text-center text-3xl font-bold text-indigo-700">Score: {Math.round(res.score * 100)}%</div>}
      <Mastery gaps={gaps} />
      {gaps.some((g) => g.gap) && <p>Weak topics: {gaps.filter((g) => g.gap).map((g) => g.topic).join(", ")}</p>}
    </div>
  );
}
