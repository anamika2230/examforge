from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models  # noqa: F401  (register tables)
from app.api import documents, quizzes, student
from app.db import Base, engine

Base.metadata.create_all(engine)

app = FastAPI(title="ExamForge")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
app.include_router(documents.router)
app.include_router(quizzes.router)
app.include_router(student.router)


@app.get("/health")
def health():
    return {"status": "ok"}
