import { useState } from "react";
import Faculty from "./Faculty";
import Student from "./Student";

export default function App() {
  const [tab, setTab] = useState<"faculty" | "student">("faculty");
  return (
    <div className="min-h-screen">
      <header className="bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow">
        <div className="mx-auto flex max-w-4xl items-center gap-4 px-6 py-4">
          <h1 className="text-2xl font-bold tracking-tight">⚒ ExamForge</h1>
          <span className="hidden text-sm text-indigo-100 sm:block">Syllabus-grounded quizzes, reviewed by you</span>
          <nav className="ml-auto flex rounded-lg bg-white/15 p-1">
            {(["faculty", "student"] as const).map((t) => (
              <button key={t} onClick={() => setTab(t)}
                className={`rounded-md px-4 py-1 text-sm font-medium capitalize ${tab === t ? "bg-white text-indigo-700" : "text-white hover:bg-white/10"}`}>{t}</button>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-4xl p-6">{tab === "faculty" ? <Faculty /> : <Student />}</main>
    </div>
  );
}
