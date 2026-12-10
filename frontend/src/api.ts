export type Badges = { source_grounded: boolean; answer_verified: boolean; distractors_checked: boolean; faculty_reviewed: boolean };
export type Q = {
  id: number; stem: string; options: string[]; topic: string; bloom: string; difficulty: string; difficulty_why: string;
  answer_index?: number; explanation?: string; review_status?: string; evidence?: string; page?: number; badges?: Badges;
};
export type Quiz = { id: number; title: string; status: string; questions: Q[] };
export type Gap = { topic: string; mastery: number; n: number; gap: boolean };

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api${path}`, init);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? r.statusText);
  return r.json();
}
const json = (method: string, body?: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
});

export const api = {
  docs: () => req<{ id: number; filename: string; chunks: number }[]>("/documents"),
  upload: (f: File) => { const fd = new FormData(); fd.append("file", f); return req("/documents", { method: "POST", body: fd }); },
  quizzes: () => req<{ id: number; title: string; status: string; questions: number; approved: number }[]>("/quizzes"),
  createQuiz: (document_id: number, title: string, n: number) => req("/quizzes", json("POST", { document_id, title, n })),
  quiz: (id: number) => req<Quiz>(`/quizzes/${id}`),
  review: (qid: number, action: string) => req<Q>(`/questions/${qid}/${action}`, json("POST")),
  edit: (qid: number, body: Partial<Q>) => req<Q>(`/questions/${qid}`, json("PATCH", body)),
  finalize: (id: number) => req(`/quizzes/${id}/finalize`, json("POST")),
  take: (id: number) => req<Quiz>(`/quizzes/${id}/take`),
  submit: (id: number, student: string, answers: Record<number, number>) =>
    req<Result>(`/quizzes/${id}/attempts`, json("POST", { student, answers })),
  practice: (student: string) => req<Q[]>(`/students/${student}/practice?k=5`),
  submitPractice: (student: string, answers: Record<number, number>) =>
    req<Result>(`/students/${student}/practice`, json("POST", { student, answers })),
  gaps: (student: string) => req<Gap[]>(`/students/${student}/gaps`),
};
export type Result = { score: number; results: { question_id: number; correct: boolean; answer_index: number; explanation: string }[]; gaps: Gap[] };
