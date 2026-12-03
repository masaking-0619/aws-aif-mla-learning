from __future__ import annotations
import json, os
from datetime import datetime, timedelta, timezone
from typing import Any
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Text, Integer, Boolean, DateTime, ForeignKey, select, inspect, text, func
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
    kind: Mapped[str] = mapped_column(String(20), default="mc")
    structure: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
class Attempt(Base):
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"))
    user_answer: Mapped[str] = mapped_column(Text)
    correct: Mapped[bool] = mapped_column(Boolean)
    answered_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
class Review(Base):
    __tablename__ = "review_schedule"
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), primary_key=True)
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    next_review_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class LegacyArchive(Base):
    __tablename__ = "legacy_archives"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[str] = mapped_column(Text)
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

class Glossary(Base):
    __tablename__ = "glossary_terms"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exam: Mapped[str] = mapped_column(String(8), default="A")
    domain: Mapped[str] = mapped_column(String(120), default="")
    term: Mapped[str] = mapped_column(String(240), index=True)
    definition: Mapped[str] = mapped_column(Text)

class StudyMemo(Base):
    __tablename__ = "study_memos"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    term: Mapped[str] = mapped_column(String(240), default="")
    body: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(30), default="memo")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

class QuizSession(Base):
    __tablename__ = "quiz_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    mode: Mapped[str] = mapped_column(String(30))
    exam: Mapped[str] = mapped_column(String(8), default="A")
    config_json: Mapped[str] = mapped_column(Text, default="{}")
    question_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Integer, default=0)

Base.metadata.create_all(engine)
# Additive migrations preserve existing local SQLite databases.
with engine.begin() as conn:
    cols={x["name"] for x in inspect(engine).get_columns("questions")}
    if "kind" not in cols: conn.execute(text("ALTER TABLE questions ADD COLUMN kind VARCHAR(20) NOT NULL DEFAULT 'mc'"))
    if "structure" not in cols: conn.execute(text("ALTER TABLE questions ADD COLUMN structure TEXT NOT NULL DEFAULT '{}'"))
    acols={x["name"] for x in inspect(engine).get_columns("attempts")}
    if "session_id" not in acols: conn.execute(text("ALTER TABLE attempts ADD COLUMN session_id VARCHAR(64)"))
app = FastAPI(title="AWS AIF / MLA Study API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class QuestionIn(BaseModel):
    id: str | None = None
    exam: str = "A"
    kind: str = "mc"
    structure: dict[str, Any] = Field(default_factory=dict)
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
    user_answer: Any
class ImportIn(BaseModel):
    questions: list[QuestionIn]

def pack(q: Question):
    return {"id":q.id,"exam":q.exam,"domain":q.domain,"topic":q.topic,"prompt":q.prompt,
            "options":json.loads(q.options),"answer":q.answer,"explanation":q.explanation,
            "source":q.source,"difficulty":q.difficulty,"approved":q.approved,
            "kind":getattr(q,"kind","mc"),"structure":json.loads(getattr(q,"structure","{}") or "{}")}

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
          source=data.source,difficulty=data.difficulty,approved=data.approved,kind=data.kind,structure=json.dumps(data.structure,ensure_ascii=False))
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
              explanation=item.explanation,source=item.source, difficulty=item.difficulty,approved=item.approved,kind=item.kind,structure=json.dumps(item.structure,ensure_ascii=False))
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
        structure=json.loads(q.structure or "{}")
        if q.kind=="ordering":
            correct=list(data.user_answer or [])==list(structure.get("correct_order",[]))
        elif q.kind=="matching":
            expected={str(x.get("left")):str(x.get("right")) for x in structure.get("pairs",[])}
            correct={str(k):str(v) for k,v in (data.user_answer or {}).items()}==expected
        elif q.kind=="case":
            answers=data.user_answer if isinstance(data.user_answer,dict) else {}
            subs=structure.get("subquestions",[])
            correct=bool(subs) and all(str(answers.get(str(i),""))==str(x.get("answer","")) for i,x in enumerate(subs))
        else:
            correct=str(data.user_answer).strip()==q.answer.strip()
        s.add(Attempt(question_id=question_id,user_answer=json.dumps(data.user_answer,ensure_ascii=False),correct=correct,answered_at=now))
        r=s.get(Review,question_id)
        if r is None: r=Review(question_id=question_id); s.add(r)
        r.streak=(r.streak or 0)+1 if correct else 0
        ease=max(1.45,2.55-(q.difficulty-1)*0.22)
        r.interval_days=min(90,max(1,round((r.interval_days or 1)*ease))) if correct else 1
        r.next_review_at=now+timedelta(days=r.interval_days)
        r.last_seen_at=now
        s.commit()
        return {"correct":correct,"answer":q.answer,"explanation":q.explanation,"kind":q.kind,"structure":structure,"next_review_at":r.next_review_at.isoformat(),"interval_days":r.interval_days}
@app.get("/api/stats")
def stats():
    with Session() as s:
        qs=list(s.scalars(select(Question))); ats=list(s.scalars(select(Attempt)))
        return {"questions":len(qs),"attempts":len(ats),"correct":sum(a.correct for a in ats),"accuracy":round(100*sum(a.correct for a in ats)/len(ats),1) if ats else 0}


# Explicit review/approval workflow. Imported and AI-generated questions stay unapproved by default.
from fastapi import Body
from pydantic import BaseModel
class ApprovalIn(BaseModel):
    approved: bool
@app.patch("/api/questions/{question_id}")
def update_question(question_id: str, data: ApprovalIn):
    with Session() as s:
        q=s.get(Question,question_id)
        if not q: raise HTTPException(404,"question not found")
        q.approved=data.approved
        s.commit()
        return pack(q)

@app.get("/api/review/due")
def due_review(limit: int = 100):
    now=datetime.now(timezone.utc)
    with Session() as s:
        rows=list(s.scalars(select(Question).where(Question.approved==True).limit(min(limit,500))))
        out=[]
        for q in rows:
            r=s.get(Review,q.id)
            if r is None or r.next_review_at.replace(tzinfo=timezone.utc)<=now:
                out.append({**pack(q),"review":None if r is None else {"interval_days":r.interval_days,"streak":r.streak,"next_review_at":r.next_review_at.isoformat()}})
        return out

class GenerateIn(BaseModel):
    prompt: str
    count: int = Field(default=5, ge=1, le=20)
    exam: str = "A"
    domain: str = ""
@app.post("/api/ai/generate")
async def ai_generate(data: GenerateIn):
    # OpenAI-compatible endpoint. Secrets stay exclusively in backend environment variables.
    import httpx
    api_key=os.getenv("AI_API_KEY")
    base=os.getenv("AI_BASE_URL","https://api.openai.com/v1").rstrip("/")
    model=os.getenv("AI_MODEL","gpt-4o-mini")
    if not api_key:
        raise HTTPException(503,"AI_API_KEY is not configured on the server")
    system=("あなたはAWS認定試験の学習問題作成者です。実際の流出問題を再現せず、オリジナルの練習問題を作成してください。"
            "正解は一つ、解説を含むJSON配列で返してください。形式: {questions:[{prompt,options,answer,explanation,domain,difficulty}]}。"
            "AWSの現行仕様に確信がない場合はその論点を避けてください。")
    user=f"試験:{data.exam} 分野:{data.domain} 問題数:{data.count} 要望:{data.prompt}"
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            resp=await client.post(base+"/chat/completions",headers={"Authorization":f"Bearer {api_key}"},
                json={"model":model,"temperature":0.4,"response_format":{"type":"json_object"},
                      "messages":[{"role":"system","content":system},{"role":"user","content":user}]})
            resp.raise_for_status()
            raw=resp.json()["choices"][0]["message"]["content"]
            parsed=json.loads(raw)
            items=parsed.get("questions",[])
            if not isinstance(items,list) or not items: raise ValueError("questions array missing")
            clean=[]
            for item in items[:data.count]:
                if not all(isinstance(item.get(k),str) and item[k].strip() for k in ("prompt","answer","explanation")): continue
                if not isinstance(item.get("options"),list) or len(item["options"])<2: continue
                clean.append({"exam":data.exam,"domain":item.get("domain") or data.domain,"topic":"",
                    "prompt":item["prompt"],"options":item["options"],"answer":item["answer"],
                    "explanation":item["explanation"],"source":"ai-generated","difficulty":int(item.get("difficulty",3)),
                    "approved":False})
            if not clean: raise ValueError("No valid question objects")
            return {"questions":clean,"approved":False,"model":model}
    except httpx.HTTPStatusError as e:
        raise HTTPException(502,f"AI provider returned HTTP {e.response.status_code}")
    except (ValueError,KeyError,TypeError) as e:
        raise HTTPException(502,f"AI response could not be validated: {e}")

@app.get("/api/glossary")
def list_glossary(exam: str | None = None, q: str = "", limit: int = 500):
    with Session() as s:
        stmt=select(Glossary)
        if exam: stmt=stmt.where(Glossary.exam==exam)
        rows=list(s.scalars(stmt.limit(min(limit,1000))))
        if q:
            needle=q.casefold()
            rows=[x for x in rows if needle in x.term.casefold() or needle in x.definition.casefold() or needle in x.domain.casefold()]
        return [{"id":x.id,"exam":x.exam,"domain":x.domain,"term":x.term,"definition":x.definition} for x in rows]

from typing import Dict
@app.post("/api/legacy/import")
def import_legacy_browser_data(payload: Dict[str, Any] = Body(...)):
    allowed={"aws_wrong","aws_memos","aws_hist","aws_intHist"}
    cleaned={k:payload[k] for k in allowed if k in payload}
    if not cleaned: raise HTTPException(400,"No recognized legacy browser data keys")
    with Session() as s:
        row=s.get(LegacyArchive,"legacy-browser-backup")
        if row is None:
            row=LegacyArchive(id="legacy-browser-backup",payload=json.dumps(cleaned,ensure_ascii=False))
            s.add(row)
        else:
            old=json.loads(row.payload); old.update(cleaned); row.payload=json.dumps(old,ensure_ascii=False)
        s.commit()
        return {"saved_keys":list(cleaned),"message":"Legacy browser data safely archived in the local database."}
@app.get("/api/legacy/status")
def legacy_status():
    with Session() as s:
        row=s.get(LegacyArchive,"legacy-browser-backup")
        if not row: return {"imported":False,"keys":[]}
        payload=json.loads(row.payload)
        return {"imported":True,"keys":list(payload),"wrong_terms":len(payload.get("aws_wrong",{})),"personal_memos":len(payload.get("aws_memos",[]))}

@app.get("/api/mistakes")
def list_mistakes(limit: int = 200):
    with Session() as s:
        attempts=list(s.scalars(select(Attempt).where(Attempt.correct==False).order_by(Attempt.answered_at.desc()).limit(2000)))
        grouped={}
        for a in attempts:
            grouped[a.question_id]=grouped.get(a.question_id,0)+1
        out=[]
        for qid,count in grouped.items():
            q=s.get(Question,qid)
            if q: out.append({**pack(q),"wrong_count":count})
        return out[:min(limit,500)]
@app.get("/api/history")
def list_history(limit: int = 100):
    with Session() as s:
        rows=list(s.scalars(select(Attempt).order_by(Attempt.answered_at.desc()).limit(min(limit,500))))
        out=[]
        for a in rows:
            q=s.get(Question,a.question_id)
            out.append({"question":pack(q) if q else None,"user_answer":a.user_answer,"correct":a.correct,"answered_at":a.answered_at.isoformat()})
        return out

@app.get("/api/backup")
def full_backup():
    with Session() as s:
        questions=[pack(q) for q in s.scalars(select(Question))]
        attempts=[{"id":a.id,"question_id":a.question_id,"user_answer":a.user_answer,"correct":a.correct,"answered_at":a.answered_at.isoformat(),"session_id":a.session_id} for a in s.scalars(select(Attempt))]
        reviews=[{"question_id":r.question_id,"interval_days":r.interval_days,"streak":r.streak,
                  "next_review_at":r.next_review_at.isoformat() if r.next_review_at else None,
                  "last_seen_at":r.last_seen_at.isoformat() if r.last_seen_at else None} for r in s.scalars(select(Review))]
        glossary=[{"id":g.id,"exam":g.exam,"domain":g.domain,"term":g.term,"definition":g.definition} for g in s.scalars(select(Glossary))]
        legacy=s.get(LegacyArchive,"legacy-browser-backup")
        return {"format":"aws-study-full-backup","version":1,"exported_at":datetime.now(timezone.utc).isoformat(),
                "questions":questions,"attempts":attempts,"reviews":reviews,"glossary":glossary,
                "memos":[{"id":m.id,"question_id":m.question_id,"term":m.term,"body":m.body,"category":m.category,"metadata":json.loads(m.metadata_json)} for m in s.scalars(select(StudyMemo))],
                "sessions":[{"id":x.id,"mode":x.mode,"exam":x.exam,"config":json.loads(x.config_json),"question_ids":json.loads(x.question_ids_json),"started_at":x.started_at.isoformat(),"completed_at":x.completed_at.isoformat() if x.completed_at else None,"total":x.total,"correct":x.correct,"score":x.score} for x in s.scalars(select(QuizSession))],
                "legacy_archive":json.loads(legacy.payload) if legacy else None}
@app.post("/api/backup/import")
def restore_backup(payload: Dict[str, Any] = Body(...)):
    if payload.get("format")!="aws-study-full-backup": raise HTTPException(400,"Unsupported backup format")
    counts={"questions":0,"attempts":0,"reviews":0,"glossary":0}
    with Session() as s:
        for x in payload.get("questions",[]):
            if s.get(Question,x["id"]): continue
            s.add(Question(id=x["id"],exam=x.get("exam","A"),domain=x.get("domain",""),topic=x.get("topic",""),
                prompt=x["prompt"],options=json.dumps(x.get("options",[]),ensure_ascii=False),answer=x["answer"],
                explanation=x.get("explanation",""),source=x.get("source","backup"),difficulty=x.get("difficulty",2),
                approved=x.get("approved",False),kind=x.get("kind","mc"),structure=json.dumps(x.get("structure",{}),ensure_ascii=False)));counts["questions"]+=1
        s.flush()
        for x in payload.get("attempts",[]):
            if s.get(Question,x["question_id"]):
                stamp=datetime.fromisoformat(x["answered_at"].replace("Z","+00:00")) if x.get("answered_at") else datetime.now(timezone.utc)
                s.add(Attempt(id=x.get("id"),question_id=x["question_id"],user_answer=x["user_answer"],correct=x["correct"],answered_at=stamp,session_id=x.get("session_id")));counts["attempts"]+=1
        for x in payload.get("reviews",[]):
            if not s.get(Question,x["question_id"]): continue
            if s.get(Review,x["question_id"]): continue
            s.add(Review(question_id=x["question_id"],interval_days=x.get("interval_days",1),streak=x.get("streak",0),
                next_review_at=datetime.fromisoformat(x["next_review_at"].replace("Z","+00:00")) if x.get("next_review_at") else datetime.now(timezone.utc),
                last_seen_at=datetime.fromisoformat(x["last_seen_at"].replace("Z","+00:00")) if x.get("last_seen_at") else None));counts["reviews"]+=1
        for x in payload.get("glossary",[]):
            if s.get(Glossary,x["id"]): continue
            s.add(Glossary(id=x["id"],exam=x.get("exam","A"),domain=x.get("domain",""),term=x["term"],definition=x["definition"]));counts["glossary"]+=1
        legacy=payload.get("legacy_archive")
        if legacy:
            row=s.get(LegacyArchive,"legacy-browser-backup")
            if row is None: s.add(LegacyArchive(id="legacy-browser-backup",payload=json.dumps(legacy,ensure_ascii=False)))
        s.commit()
    return {"imported":counts,"duplicates_skipped":True}
