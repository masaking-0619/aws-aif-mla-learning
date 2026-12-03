from __future__ import annotations
import json, os
from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Text, Integer, Boolean, DateTime, ForeignKey, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DB_URL = os.getenv("DATABASE_URL", "sqlite:///./study.db")
engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
Session = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase): pass
class Question(Base):
    __tablename__ = "questions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exam: Mapped[str] = mapped_column(String(8), default="A")
    domain: Mapped[str] = mapped_column(String(120), default="")
    topic: Mapped[str] = mapped_column(String(120), default="")
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[str] = mapped_column(Text, default="[]")
    answer: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(30), default="manual")
    difficulty: Mapped[int] = mapped_column(Integer, default=2)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"))
    user_answer: Mapped[str] = mapped_column(Text)
    correct: Mapped[bool] = mapped_column(Boolean)
    answered_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
class Review(Base):
    __tablename__ = "review_schedule"
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), primary_key=True)
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    next_review_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

Base.metadata.create_all(engine)
app = FastAPI(title="AWS AIF / MLA Study API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class QuestionIn(BaseModel):
    id: str | None = None
    exam: str = "A"
    domain: str = ""
    topic: str = ""
    prompt: str
    options: list[Any] = Field(default_factory=list)
    answer: str
    explanation: str = ""
    source: str = "manual"
    difficulty: int = Field(default=2, ge=1, le=5)
    approved: bool = False
class AttemptIn(BaseModel):
    user_answer: str
class ImportIn(BaseModel):
    questions: list[QuestionIn]

def pack(q: Question):
    return {"id":q.id,"exam":q.exam,"domain":q.domain,"topic":q.topic,"prompt":q.prompt,
            "options":json.loads(q.options),"answer":q.answer,"explanation":q.explanation,
            "source":q.source,"difficulty":q.difficulty,"approved":q.approved}

@app.get("/api/health")
def health(): return {"status":"ok","database":"connected"}
@app.get("/api/questions")
def list_questions(exam: str | None = None, approved: bool | None = None, due: bool = False, limit: int = 500):
    with Session() as s:
        stmt=select(Question)
        if exam: stmt=stmt.where(Question.exam==exam)
        if approved is not None: stmt=stmt.where(Question.approved==approved)
        rows=list(s.scalars(stmt.limit(min(limit,1000))))
        if due:
            now=datetime.now(timezone.utc)
            rows=[q for q in rows if (r:=s.get(Review,q.id)) is None or r.next_review_at.replace(tzinfo=timezone.utc)<=now]
        return [pack(q) for q in rows]
@app.post("/api/questions")
def create_question(data: QuestionIn):
    import uuid
    qid=data.id or str(uuid.uuid4())
    with Session() as s:
        if s.get(Question,qid): raise HTTPException(409,"question id already exists")
        q=Question(id=qid,exam=data.exam,domain=data.domain,topic=data.topic,prompt=data.prompt,
          options=json.dumps(data.options,ensure_ascii=False),answer=data.answer,explanation=data.explanation,
          source=data.source,difficulty=data.difficulty,approved=data.approved)
        s.add(q); s.commit(); return pack(q)
@app.post("/api/questions/import")
def import_questions(data: ImportIn):
    created=[]; skipped=[]
    with Session() as s:
        for item in data.questions:
            qid=item.id
            if qid and s.get(Question,qid): skipped.append(qid); continue
            import uuid
            q=Question(id=qid or str(uuid.uuid4()),exam=item.exam,domain=item.domain,topic=item.topic,
              prompt=item.prompt,options=json.dumps(item.options,ensure_ascii=False),answer=item.answer,
              explanation=item.explanation,source=item.source, difficulty=item.difficulty,approved=item.approved)
            s.add(q); created.append(q.id)
        s.commit()
    return {"created":created,"skipped_duplicates":skipped}
@app.get("/api/export")
def export_questions():
    with Session() as s: return {"version":1,"exported_at":datetime.now(timezone.utc).isoformat(),"questions":[pack(q) for q in s.scalars(select(Question))]}
@app.post("/api/questions/{question_id}/attempt")
def record_attempt(question_id: str, data: AttemptIn):
    now=datetime.now(timezone.utc)
    with Session() as s:
        q=s.get(Question,question_id)
        if not q: raise HTTPException(404,"question not found")
        correct=data.user_answer.strip()==q.answer.strip()
        s.add(Attempt(question_id=question_id,user_answer=data.user_answer,correct=correct,answered_at=now))
        r=s.get(Review,question_id)
        if r is None: r=Review(question_id=question_id); s.add(r)
        r.streak=r.streak+1 if correct else 0
        r.interval_days=min(60,max(1,round(r.interval_days*(2.2 if correct else 0.35)))) if correct else 1
        r.next_review_at=now+timedelta(days=r.interval_days)
        r.last_seen_at=now
        s.commit()
        return {"correct":correct,"answer":q.answer,"explanation":q.explanation,"next_review_at":r.next_review_at.isoformat(),"interval_days":r.interval_days}
@app.get("/api/stats")
def stats():
    with Session() as s:
        qs=list(s.scalars(select(Question))); ats=list(s.scalars(select(Attempt)))
        return {"questions":len(qs),"attempts":len(ats),"correct":sum(a.correct for a in ats),"accuracy":round(100*sum(a.correct for a in ats)/len(ats),1) if ats else 0}
