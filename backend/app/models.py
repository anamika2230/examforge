from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    chunks: Mapped[list["Chunk"]] = relationship(cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"
    id: Mapped[int] = mapped_column(primary_key=True)  # also the Qdrant point id
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)


class Quiz(Base):
    __tablename__ = "quizzes"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft|generating|review|final
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    questions: Mapped[list["Question"]] = relationship(cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"))
    chunk_id: Mapped[int] = mapped_column(ForeignKey("chunks.id"))  # evidence passage
    stem: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON)  # 4 strings
    answer_index: Mapped[int] = mapped_column(Integer)
    explanation: Mapped[str] = mapped_column(Text, default="")
    topic: Mapped[str] = mapped_column(String(100), default="")
    bloom_level: Mapped[str] = mapped_column(String(20), default="remember")
    difficulty: Mapped[str] = mapped_column(String(10), default="easy")
    difficulty_why: Mapped[str] = mapped_column(String(200), default="")
    review_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected
    # explicit validation levels (never conflate automated checks with faculty review)
    source_grounded: Mapped[bool] = mapped_column(Boolean, default=False)
    answer_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    distractors_checked: Mapped[bool] = mapped_column(Boolean, default=False)
    faculty_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)


class ReviewEvent(Base):
    __tablename__ = "review_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id"))
    action: Mapped[str] = mapped_column(String(20))  # approve|edit|reject|revalidate
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"))
    student: Mapped[str] = mapped_column(String(100))
    score: Mapped[float] = mapped_column(Float, default=0.0)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)  # {question_id: chosen_index}
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TopicMastery(Base):
    __tablename__ = "topic_mastery"
    id: Mapped[int] = mapped_column(primary_key=True)
    student: Mapped[str] = mapped_column(String(100), index=True)
    topic: Mapped[str] = mapped_column(String(100))
    mastery: Mapped[float] = mapped_column(Float, default=0.5)  # EMA of correctness
    n: Mapped[int] = mapped_column(Integer, default=0)
