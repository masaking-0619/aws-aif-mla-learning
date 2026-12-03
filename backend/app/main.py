from __future__ import annotations
import json, os, httpx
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
    pilot: Mapped[bool] = mapped_column(Boolean, default=False)
    integrated_pilot: Mapped[bool] = mapped_column(Boolean, default=False)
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
    if "pilot" not in cols: conn.execute(text("ALTER TABLE questions ADD COLUMN pilot BOOLEAN NOT NULL DEFAULT 0"))
    if "integrated_pilot" not in cols: conn.execute(text("ALTER TABLE questions ADD COLUMN integrated_pilot BOOLEAN NOT NULL DEFAULT 0"))
    acols={x["name"] for x in inspect(engine).get_columns("attempts")}
    if "session_id" not in acols: conn.execute(text("ALTER TABLE attempts ADD COLUMN session_id VARCHAR(64)"))
app = FastAPI(title="AWS AIF / MLA Study API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class QuestionIn(BaseModel):
    id: str | None = None
    exam: str = "A"
    kind: str = "mc"
    structure: dict[str, Any] = Field(default_factory=dict)
    pilot: bool = False
    integrated_pilot: bool = False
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
    session_id: str | None = None
class ImportIn(BaseModel):
    questions: list[QuestionIn]

def unpack_answer(value: str):
    try: return json.loads(value)
    except (ValueError,TypeError): return value

def pack(q: Question):
    return {"id":q.id,"exam":q.exam,"domain":q.domain,"topic":q.topic,"prompt":q.prompt,
            "options":json.loads(q.options),"answer":q.answer,"explanation":q.explanation,
            "source":q.source,"difficulty":q.difficulty,"approved":q.approved,
            "kind":getattr(q,"kind","mc"),"structure":json.loads(getattr(q,"structure","{}") or "{}"),"pilot":getattr(q,"pilot",False),"integrated_pilot":getattr(q,"integrated_pilot",False),"created_at":q.created_at.isoformat() if q.created_at else None}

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
          source=data.source,difficulty=data.difficulty,approved=data.approved,kind=data.kind,structure=json.dumps(data.structure,ensure_ascii=False),pilot=data.pilot,integrated_pilot=data.integrated_pilot)
        s.add(q); s.commit(); return pack(q)
@app.post("/api/questions/import")
def import_questions(data: ImportIn):
    created=[]; skipped=[]
    with Session() as s:
        for item in data.questions:
            qid=item.id
            if qid and s.get(Question,qid): skipped.append(qid); continue
            try: _validate_question(item.kind,item.structure,item.options,item.answer)
            except HTTPException: skipped.append(qid or "invalid-question"); continue
            normalized=" ".join(item.prompt.casefold().split())
            if any(" ".join(x.prompt.casefold().split())==normalized for x in s.scalars(select(Question).limit(3000))):
                skipped.append(qid or "duplicate-prompt"); continue
            import uuid
            q=Question(id=qid or str(uuid.uuid4()),exam=item.exam,domain=item.domain,topic=item.topic,
              prompt=item.prompt,options=json.dumps(item.options,ensure_ascii=False),answer=item.answer,
              explanation=item.explanation,source=item.source, difficulty=item.difficulty,approved=False,kind=item.kind,structure=json.dumps(item.structure,ensure_ascii=False),pilot=item.pilot,integrated_pilot=item.integrated_pilot)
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
            scored=[(i,x) for i,x in enumerate(subs) if not x.get("unscored")]
            correct=bool(scored) and all(str(answers.get(str(i),""))==str(x.get("answer","")) for i,x in scored)
        else:
            correct=str(data.user_answer).strip()==q.answer.strip()
        s.add(Attempt(question_id=question_id,user_answer=json.dumps(data.user_answer,ensure_ascii=False),correct=correct,answered_at=now,session_id=data.session_id))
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
        return {"questions":len(qs),"approved":sum(q.approved for q in qs),"attempts":len(ats),"correct":sum(a.correct for a in ats),"accuracy":round(100*sum(a.correct for a in ats)/len(ats),1) if ats else 0,"sessions":len(list(s.scalars(select(QuizSession))))}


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
    kinds: list[str] = Field(default_factory=lambda:["mc"])
@app.post("/api/ai/generate")
async def ai_generate(data: GenerateIn):
    # OpenAI-compatible / Anthropic endpoint. Secrets stay exclusively in backend environment variables.
    api_key=os.getenv("AI_API_KEY")
    provider=os.getenv("AI_PROVIDER","openai").strip().lower()
    default_base="https://api.anthropic.com/v1" if provider=="anthropic" else "https://api.openai.com/v1"
    base=os.getenv("AI_BASE_URL",default_base).rstrip("/")
    default_model="claude-sonnet-4-5" if provider=="anthropic" else "gpt-4o-mini"
    model=os.getenv("AI_MODEL",default_model)
    if not api_key:
        raise HTTPException(503,"AI_API_KEY is not configured on the server")
    if provider not in {"openai","openai-compatible","anthropic"}:
        raise HTTPException(400,"AI_PROVIDER must be openai, openai-compatible or anthropic")
    system=("あなたはAWS認定試験の学習問題作成者です。実際の流出問題を再現せず、オリジナルの練習問題を作成してください。"
            "正解と解説を含むJSON配列を返してください。形式: {questions:[{kind,prompt,options,answer,explanation,domain,difficulty,structure}]}。"
            "kindはmc, ordering, matching, caseのいずれか。orderingはstructure.itemsとstructure.correct_order(0始まりindex配列)、matchingはstructure.pairs([{left,right}])、caseはstructure.scenarioとstructure.subquestions([{prompt,options,answer,explanation}])を含めます。"
            "AWSの現行仕様に確信がない場合はその論点を避けてください。")
    user=f"試験:{data.exam} 分野:{data.domain} 問題数:{data.count} 要望:{data.prompt}"
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            if provider=="anthropic":
                resp=await client.post(base+"/messages",headers={"x-api-key":api_key,"anthropic-version":"2023-06-01"},
                    json={"model":model,"max_tokens":8192,"temperature":0.4,"system":system,
                          "messages":[{"role":"user","content":user+" JSONオブジェクトのみを返してください。"}]})
                resp.raise_for_status()
                raw="".join(part.get("text","") for part in resp.json().get("content",[]) if part.get("type")=="text").strip()
            else:
                resp=await client.post(base+"/chat/completions",headers={"Authorization":f"Bearer {api_key}"},
                    json={"model":model,"temperature":0.4,"response_format":{"type":"json_object"},
                          "messages":[{"role":"system","content":system},{"role":"user","content":user}]})
                resp.raise_for_status()
                raw=resp.json()["choices"][0]["message"]["content"]
            if raw.startswith("```"):
                raw=raw.split("\n",1)[1].rsplit("```",1)[0].strip()
            parsed=json.loads(raw)
            items=parsed.get("questions",[])
            if not isinstance(items,list) or not items: raise ValueError("questions array missing")
            clean=[]
            for item in items[:data.count]:
                if not all(isinstance(item.get(k),str) and item[k].strip() for k in ("prompt","answer","explanation")): continue
                kind=item.get("kind","mc");structure=item.get("structure",{})
                if kind=="mc" and (not isinstance(item.get("options"),list) or len(item["options"])<2): continue
                if not isinstance(item.get("options",[]),list): continue
                if kind not in data.kinds: continue
                try: _validate_question(kind,structure,item["options"],item["answer"])
                except HTTPException: continue
                clean.append({"exam":data.exam,"domain":item.get("domain") or data.domain,"topic":"",
                    "prompt":item["prompt"],"options":item["options"],"answer":item["answer"],
                    "explanation":item["explanation"],"source":"ai-generated","difficulty":max(1,min(5,int(item.get("difficulty",3)))),
                    "kind":kind,"structure":structure,"approved":False})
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
            row=LegacyArchive(id="legacy-browser-backup",payload=json.dumps(cleaned,ensure_ascii=False));s.add(row)
        else:
            old=json.loads(row.payload); old.update(cleaned); row.payload=json.dumps(old,ensure_ascii=False)
        migrated={"memos":0,"mistakes":0}
        # Turn the legacy personal notebook into editable first-class memos while retaining the untouched raw archive.
        for i,item in enumerate(cleaned.get("aws_memos",[]) if isinstance(cleaned.get("aws_memos"),list) else []):
            body=str(item.get("text","") if isinstance(item,dict) else item).strip()
            if body and not s.get(StudyMemo,"legacy-memo-"+str(i)):
                s.add(StudyMemo(id="legacy-memo-"+str(i),body=body,term="",category="memo",metadata_json=json.dumps({"legacy":True,"source_item":item},ensure_ascii=False)));migrated["memos"]+=1
            if isinstance(item,dict) and item.get("src") and body:
                pair=re.match(r"^(.+?)(?:→|=>|:|：)[ ]*(.+)$",body,re.S)
                if pair:
                    gid="legacy-user-term-"+hashlib.sha256(pair.group(1).strip().encode()).hexdigest()[:20]
                    if not s.get(Glossary,gid): s.add(Glossary(id=gid,exam="A",domain="ユーザー追加",term=pair.group(1).strip(),definition=pair.group(2).strip()))
        wrong=cleaned.get("aws_wrong",{})
        if isinstance(wrong,dict):
            for term,item in wrong.items():
                if not isinstance(item,dict): item={"n":1,"memo":str(item)}
                memo=str(item.get("memo","")).strip()
                body=f"旧版の間違いノート: {int(item.get('n',0) or 0)}回誤答 / 復習正解 {int(item.get('ok',0) or 0)}回"
                if memo: body+="\n"+memo
                mid="legacy-wrong-"+hashlib.sha256(str(term).encode()).hexdigest()[:24]
                if not s.get(StudyMemo,mid):
                    s.add(StudyMemo(id=mid,term=str(term),body=body,category="mistake",metadata_json=json.dumps({"legacy":True,"wrong_count":item.get("n",0),"corrected_count":item.get("ok",0),"last":item.get("last")},ensure_ascii=False)));migrated["mistakes"]+=1
        s.commit()
        # Build stable glossary question IDs, then schedule every legacy wrong term for review.
        if isinstance(wrong,dict) and wrong:
            build_glossary_practice(exam="all",domain="")
            with Session() as s2:
                all_terms=list(s2.scalars(select(Glossary)))
                for term,item in wrong.items():
                    g=next((x for x in all_terms if x.term.casefold()==str(term).casefold()),None)
                    if not g: continue
                    for direction in ("term-to-definition","definition-to-term"):
                        qid="glossary-"+hashlib.sha256((g.id+direction).encode()).hexdigest()[:24]
                        if not s2.get(Question,qid): continue
                        r=s2.get(Review,qid)
                        if r is None: r=Review(question_id=qid);s2.add(r)
                        r.interval_days=1;r.streak=0;r.next_review_at=datetime.now(timezone.utc)
                        if isinstance(item,dict) and item.get("last"):
                            try:
                                stamp=float(item["last"]);stamp=stamp/1000 if stamp>100000000000 else stamp
                                r.last_seen_at=datetime.fromtimestamp(stamp,timezone.utc)
                            except (ValueError,TypeError,OverflowError): pass
                        migrated["memos"]+=0;migrated.setdefault("review_questions",0);migrated["review_questions"]+=1
                s2.commit()
        return {"saved_keys":list(cleaned),"migrated":migrated,"message":"Raw legacy data archived; memo, mistake-note and review-queue items migrated."}
@app.get("/api/legacy/status")
def legacy_status():
    with Session() as s:
        row=s.get(LegacyArchive,"legacy-browser-backup")
        if not row: return {"imported":False,"keys":[]}
        payload=json.loads(row.payload)
        memos=list(s.scalars(select(StudyMemo)))
        return {"imported":True,"keys":list(payload),"wrong_terms":len(payload.get("aws_wrong",{})),"personal_memos":len(payload.get("aws_memos",[])),"migrated_memos":len([m for m in memos if m.metadata_json and json.loads(m.metadata_json).get("legacy")])}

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
            out.append({"question":pack(q) if q else None,"user_answer":unpack_answer(a.user_answer),"correct":a.correct,"answered_at":a.answered_at.isoformat(),"session_id":a.session_id})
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
                "memos":[{"id":m.id,"question_id":m.question_id,"term":m.term,"body":m.body,"category":m.category,"metadata":json.loads(m.metadata_json),"created_at":m.created_at.isoformat(),"updated_at":m.updated_at.isoformat()} for m in s.scalars(select(StudyMemo))],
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
                approved=x.get("approved",False),kind=x.get("kind","mc"),structure=json.dumps(x.get("structure",{}),ensure_ascii=False),pilot=x.get("pilot",False),integrated_pilot=x.get("integrated_pilot",False),created_at=datetime.fromisoformat(x["created_at"].replace("Z","+00:00")) if x.get("created_at") else datetime.now(timezone.utc)));counts["questions"]+=1
        s.flush()
        existing_attempt_ids=set(s.scalars(select(Attempt.id)))
        for x in payload.get("attempts",[]):
            attempt_id=x.get("id")
            if attempt_id is not None and attempt_id in existing_attempt_ids: continue
            if s.get(Question,x["question_id"]):
                stamp=datetime.fromisoformat(x["answered_at"].replace("Z","+00:00")) if x.get("answered_at") else datetime.now(timezone.utc)
                s.add(Attempt(id=attempt_id,question_id=x["question_id"],user_answer=x["user_answer"],correct=x["correct"],answered_at=stamp,session_id=x.get("session_id")));counts["attempts"]+=1
                if attempt_id is not None: existing_attempt_ids.add(attempt_id)
        for x in payload.get("reviews",[]):
            if not s.get(Question,x["question_id"]): continue
            if s.get(Review,x["question_id"]): continue
            s.add(Review(question_id=x["question_id"],interval_days=x.get("interval_days",1),streak=x.get("streak",0),
                next_review_at=datetime.fromisoformat(x["next_review_at"].replace("Z","+00:00")) if x.get("next_review_at") else datetime.now(timezone.utc),
                last_seen_at=datetime.fromisoformat(x["last_seen_at"].replace("Z","+00:00")) if x.get("last_seen_at") else None));counts["reviews"]+=1
        for x in payload.get("glossary",[]):
            if s.get(Glossary,x["id"]): continue
            s.add(Glossary(id=x["id"],exam=x.get("exam","A"),domain=x.get("domain",""),term=x["term"],definition=x["definition"]));counts["glossary"]+=1
        for x in payload.get("memos",[]):
            if s.get(StudyMemo,x["id"]): continue
            s.add(StudyMemo(id=x["id"],question_id=x.get("question_id"),term=x.get("term",""),body=x["body"],category=x.get("category","memo"),metadata_json=json.dumps(x.get("metadata",{}),ensure_ascii=False),created_at=datetime.fromisoformat(x["created_at"].replace("Z","+00:00")) if x.get("created_at") else datetime.now(timezone.utc),updated_at=datetime.fromisoformat(x["updated_at"].replace("Z","+00:00")) if x.get("updated_at") else datetime.now(timezone.utc)));counts.setdefault("memos",0);counts["memos"]+=1
        for x in payload.get("sessions",[]):
            if s.get(QuizSession,x["id"]): continue
            s.add(QuizSession(id=x["id"],mode=x["mode"],exam=x.get("exam","A"),config_json=json.dumps(x.get("config",{}),ensure_ascii=False),question_ids_json=json.dumps(x.get("question_ids",[]),ensure_ascii=False),started_at=datetime.fromisoformat(x["started_at"].replace("Z","+00:00")),completed_at=datetime.fromisoformat(x["completed_at"].replace("Z","+00:00")) if x.get("completed_at") else None,total=x.get("total",0),correct=x.get("correct",0),score=x.get("score",0)));counts.setdefault("sessions",0);counts["sessions"]+=1
        legacy=payload.get("legacy_archive")
        if legacy:
            row=s.get(LegacyArchive,"legacy-browser-backup")
            if row is None: s.add(LegacyArchive(id="legacy-browser-backup",payload=json.dumps(legacy,ensure_ascii=False)))
        s.commit()
    return {"imported":counts,"duplicates_skipped":True}


# Full-feature workflows: sessions, memos, question formats, glossary-generated practice.
import uuid, hashlib, re
from pydantic import BaseModel, Field
class MemoIn(BaseModel):
    question_id: str | None = None
    term: str = ""
    body: str
    category: str = "memo"
    metadata: dict[str, Any] = Field(default_factory=dict)
class MemoUpdate(BaseModel):
    term: str | None = None
    body: str | None = None
    category: str | None = None
class SessionIn(BaseModel):
    mode: str
    exam: str = "A"
    config: dict[str, Any] = Field(default_factory=dict)
    question_ids: list[str] = Field(default_factory=list)
class SessionComplete(BaseModel):
    total: int
    correct: int
    score: float = 0
class FullQuestionUpdate(BaseModel):
    exam: str | None = None
    domain: str | None = None
    topic: str | None = None
    prompt: str | None = None
    options: list[Any] | None = None
    answer: str | None = None
    explanation: str | None = None
    difficulty: int | None = None
    kind: str | None = None
    structure: dict[str, Any] | None = None
    approved: bool | None = None

def _memo(m):
    return {"id":m.id,"question_id":m.question_id,"term":m.term,"body":m.body,"category":m.category,
            "metadata":json.loads(m.metadata_json or "{}"),"created_at":m.created_at.isoformat(),"updated_at":m.updated_at.isoformat()}
def _validate_question(kind, structure, options, answer):
    if kind not in {"mc","ordering","matching","case"}: raise HTTPException(400,"Unsupported question kind")
    def values(items):
        return [str(x.get("value",x.get("label",""))) if isinstance(x,dict) else str(x) for x in items]
    if kind=="mc":
        vals=values(options)
        if len(vals)<2 or len(set(vals))!=len(vals): raise HTTPException(400,"Multiple-choice questions need at least two unique options")
        if str(answer) not in vals: raise HTTPException(400,"The correct answer must match one of the options")
    if kind=="ordering":
        items=structure.get("items",[]); order=structure.get("correct_order",[])
        if len(items)<2 or any(not str(x).strip() for x in items) or len(set(items))!=len(items) or len(items)!=len(order) or sorted(order)!=list(range(len(items))): raise HTTPException(400,"Ordering requires unique items and a valid correct_order index list")
    if kind=="matching":
        pairs=structure.get("pairs",[])
        if len(pairs)<2 or any(not x.get("left") or not x.get("right") for x in pairs): raise HTTPException(400,"Matching requires at least two complete pairs")
        if len({str(x["left"]) for x in pairs})!=len(pairs) or len({str(x["right"]) for x in pairs})!=len(pairs): raise HTTPException(400,"Matching left and right values must be unique")
    if kind=="case":
        subs=structure.get("subquestions",[])
        if not structure.get("scenario") or len(subs)<1: raise HTTPException(400,"Case study requires a scenario and at least one subquestion")
        for x in subs:
            vals=values(x.get("options",[]))
            if not x.get("prompt") or len(vals)<2 or len(set(vals))!=len(vals) or str(x.get("answer","")) not in vals:
                raise HTTPException(400,"Each case subquestion needs a prompt, unique options and a valid answer")

@app.get("/api/questions/full")
def list_questions_full(exam: str | None = None, kind: str | None = None, domain: str | None = None, q: str = "", approved: bool | None = None, limit: int = 1000):
    with Session() as s:
        stmt=select(Question)
        if exam: stmt=stmt.where(Question.exam==exam)
        if kind: stmt=stmt.where(Question.kind==kind)
        if domain: stmt=stmt.where(Question.domain==domain)
        if approved is not None: stmt=stmt.where(Question.approved==approved)
        rows=list(s.scalars(stmt.order_by(Question.created_at.desc()).limit(min(limit,2000))))
        needle=q.casefold().strip()
        if needle: rows=[x for x in rows if needle in (x.prompt+" "+x.domain+" "+x.topic).casefold()]
        return [pack(x) for x in rows]

@app.post("/api/questions/full")
def create_full_question(data: QuestionIn):
    _validate_question(data.kind,data.structure,data.options,data.answer)
    qid=data.id or str(uuid.uuid4())
    with Session() as s:
        if s.get(Question,qid): raise HTTPException(409,"Question ID already exists")
        q=Question(id=qid,exam=data.exam,domain=data.domain,topic=data.topic,prompt=data.prompt,
            options=json.dumps(data.options,ensure_ascii=False),answer=data.answer,explanation=data.explanation,
            source=data.source,difficulty=data.difficulty,approved=data.approved,kind=data.kind,
            structure=json.dumps(data.structure,ensure_ascii=False))
        s.add(q);s.commit();return pack(q)

@app.put("/api/questions/{question_id}/full")
def update_full_question(question_id: str, data: FullQuestionUpdate):
    with Session() as s:
        q=s.get(Question,question_id)
        if not q: raise HTTPException(404,"Question not found")
        vals=data.model_dump(exclude_unset=True)
        kind=vals.get("kind",q.kind);structure=vals.get("structure",json.loads(q.structure or "{}"))
        options=vals.get("options",json.loads(q.options or "[]"));answer=vals.get("answer",q.answer)
        _validate_question(kind,structure,options,answer)
        if any(k in vals for k in ("prompt","options","answer","explanation","kind","structure","domain","topic")) and "approved" not in vals:
            q.approved=False
        for k,v in vals.items():
            if k=="options": q.options=json.dumps(v,ensure_ascii=False)
            elif k=="structure": q.structure=json.dumps(v,ensure_ascii=False)
            else: setattr(q,k,v)
        s.commit();return pack(q)

@app.delete("/api/questions/{question_id}")
def delete_question(question_id: str):
    with Session() as s:
        q=s.get(Question,question_id)
        if not q: raise HTTPException(404,"Question not found")
        for a in list(s.scalars(select(Attempt).where(Attempt.question_id==question_id))): s.delete(a)
        r=s.get(Review,question_id)
        if r: s.delete(r)
        for m in list(s.scalars(select(StudyMemo).where(StudyMemo.question_id==question_id))): s.delete(m)
        s.delete(q);s.commit();return {"deleted":question_id}

@app.get("/api/memos")
def list_memos(category: str | None = None, q: str = "", limit: int = 500):
    with Session() as s:
        stmt=select(StudyMemo).order_by(StudyMemo.updated_at.desc())
        if category: stmt=stmt.where(StudyMemo.category==category)
        rows=list(s.scalars(stmt.limit(min(limit,1000))))
        needle=q.casefold()
        if needle: rows=[m for m in rows if needle in (m.term+" "+m.body).casefold()]
        return [_memo(m) for m in rows]
@app.post("/api/memos")
def create_memo(data: MemoIn):
    mid=str(uuid.uuid4());now=datetime.now(timezone.utc)
    with Session() as s:
        m=StudyMemo(id=mid,question_id=data.question_id,term=data.term,body=data.body,category=data.category,
            metadata_json=json.dumps(data.metadata,ensure_ascii=False),created_at=now,updated_at=now)
        s.add(m);s.commit();return _memo(m)
@app.put("/api/memos/{memo_id}")
def update_memo(memo_id: str, data: MemoUpdate):
    with Session() as s:
        m=s.get(StudyMemo,memo_id)
        if not m: raise HTTPException(404,"Memo not found")
        for k,v in data.model_dump(exclude_unset=True).items(): setattr(m,k,v)
        m.updated_at=datetime.now(timezone.utc);s.commit();return _memo(m)
@app.delete("/api/memos/{memo_id}")
def delete_memo(memo_id: str):
    with Session() as s:
        m=s.get(StudyMemo,memo_id)
        if not m: raise HTTPException(404,"Memo not found")
        s.delete(m);s.commit();return {"deleted":memo_id}

@app.post("/api/sessions")
def start_session(data: SessionIn):
    sid=str(uuid.uuid4())
    with Session() as s:
        x=QuizSession(id=sid,mode=data.mode,exam=data.exam,config_json=json.dumps(data.config,ensure_ascii=False),
            question_ids_json=json.dumps(data.question_ids,ensure_ascii=False))
        s.add(x);s.commit()
        return {"id":sid,"mode":x.mode,"started_at":x.started_at.isoformat()}
@app.patch("/api/sessions/{session_id}/complete")
def complete_session(session_id: str, data: SessionComplete):
    with Session() as s:
        x=s.get(QuizSession,session_id)
        if not x: raise HTTPException(404,"Session not found")
        x.total=data.total;x.correct=data.correct;x.score=data.score;x.completed_at=datetime.now(timezone.utc)
        s.commit();return {"id":x.id,"total":x.total,"correct":x.correct,"score":x.score,"completed_at":x.completed_at.isoformat()}
@app.get("/api/sessions")
def list_sessions(limit: int = 100):
    with Session() as s:
        rows=list(s.scalars(select(QuizSession).order_by(QuizSession.started_at.desc()).limit(min(limit,500))))
        return [{"id":x.id,"mode":x.mode,"exam":x.exam,"config":json.loads(x.config_json),"question_ids":json.loads(x.question_ids_json),"started_at":x.started_at.isoformat(),"completed_at":x.completed_at.isoformat() if x.completed_at else None,"total":x.total,"correct":x.correct,"score":x.score} for x in rows]

@app.post("/api/practice/glossary")
def build_glossary_practice(exam: str = "A", domain: str = ""):
    with Session() as s:
        stmt=select(Glossary)
        if exam!="all": stmt=stmt.where(Glossary.exam==exam)
        if domain: stmt=stmt.where(Glossary.domain==domain)
        terms=list(s.scalars(stmt))
        created=[]
        for x in terms:
            peers=[y for y in terms if y.id!=x.id and y.exam==x.exam]
            if len(peers)<3: peers=[y for y in s.scalars(select(Glossary).where(Glossary.exam==x.exam)) if y.id!=x.id]
            if len(peers)<1: continue
            distractors=sorted(peers,key=lambda y:hashlib.sha256((x.id+y.id).encode()).hexdigest())[:3]
            if not distractors: continue
            for direction in ("term-to-definition","definition-to-term"):
                qid="glossary-"+hashlib.sha256((x.id+direction).encode()).hexdigest()[:24]
                if s.get(Question,qid): continue
                correct=x.definition if direction=="term-to-definition" else x.term
                opts=list(dict.fromkeys([correct]+[y.definition if direction=="term-to-definition" else y.term for y in distractors]))
                if len(opts)<2: continue
                opts=sorted(opts,key=lambda v:hashlib.sha256((qid+v).encode()).hexdigest())
                q=Question(id=qid,exam=x.exam,domain=x.domain,topic=x.term,
                    prompt=(f"「{x.term}」の説明として正しいものはどれですか。" if direction=="term-to-definition" else f"次の説明に該当する用語はどれですか。\n{x.definition}"),
                    options=json.dumps(opts,ensure_ascii=False),answer=correct,
                    explanation=f"{x.term}: {x.definition}",source="glossary-generated",difficulty=2,approved=True,kind="mc",structure="{}")
                s.add(q);created.append(qid)
        s.commit()
        ids=set(created)
        # Include all matching generated items, including those created on previous runs.
        rows=list(s.scalars(select(Question).where(Question.source=="glossary-generated")))
        if exam!="all": rows=[q for q in rows if q.exam==exam]
        if domain: rows=[q for q in rows if q.domain==domain]
        return [pack(q) for q in rows]

@app.get("/api/history")
def list_history_full(limit: int = 200):
    with Session() as s:
        rows=list(s.scalars(select(Attempt).order_by(Attempt.answered_at.desc()).limit(min(limit,1000))))
        out=[]
        for a in rows:
            q=s.get(Question,a.question_id)
            out.append({"question":pack(q) if q else None,"user_answer":json.loads(a.user_answer) if a.user_answer.startswith(("[","{")) else a.user_answer,"correct":a.correct,"answered_at":a.answered_at.isoformat(),"session_id":a.session_id})
        return out

@app.get("/api/review/queue")
def review_queue(exam: str = "A", limit: int = 200):
    now=datetime.now(timezone.utc)
    with Session() as s:
        reviews=list(s.scalars(select(Review).order_by(Review.next_review_at.asc()).limit(3000)))
        out=[]
        for r in reviews:
            if r.next_review_at.replace(tzinfo=timezone.utc)>now: continue
            q=s.get(Question,r.question_id)
            if not q or not q.approved or q.pilot or q.source=="legacy-integrated": continue
            if exam!="all" and q.exam!=exam: continue
            out.append({**pack(q),"review":{"interval_days":r.interval_days,"streak":r.streak,"next_review_at":r.next_review_at.isoformat(),"last_seen_at":r.last_seen_at.isoformat() if r.last_seen_at else None}})
        return out[:min(limit,500)]

class GlossaryIn(BaseModel):
    exam: str = "A"
    domain: str = ""
    term: str
    definition: str
@app.post("/api/glossary")
def create_glossary(data: GlossaryIn):
    gid="user-term-"+hashlib.sha256((data.exam+data.term).casefold().encode()).hexdigest()[:24]
    with Session() as s:
        existing=s.get(Glossary,gid)
        if existing:
            existing.definition=data.definition;existing.domain=data.domain;s.commit();return {"id":gid,"updated":True}
        s.add(Glossary(id=gid,exam=data.exam,domain=data.domain,term=data.term,definition=data.definition));s.commit()
        return {"id":gid,"created":True}
@app.delete("/api/glossary/{term_id}")
def delete_glossary(term_id: str):
    with Session() as s:
        x=s.get(Glossary,term_id)
        if not x: raise HTTPException(404,"Term not found")
        s.delete(x);s.commit();return {"deleted":term_id}

@app.get("/api/legacy/archive")
def get_legacy_archive():
    with Session() as s:
        row=s.get(LegacyArchive,"legacy-browser-backup")
        if not row: return {"imported":False,"data":{}}
        return {"imported":True,"data":json.loads(row.payload)}
