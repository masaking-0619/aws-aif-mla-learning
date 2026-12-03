"""Idempotently import the 2026-12 legacy glossary and original question bank."""
import json
from pathlib import Path
from app.main import Session, Question, Glossary
DATA=json.loads((Path(__file__).parent/"legacy_seed.json").read_text(encoding="utf-8"))
with Session() as s:
    added_q=added_g=0
    for x in DATA["questions"]:
        if s.get(Question,x["id"]): continue
        s.add(Question(id=x["id"],exam=x["exam"],domain=x["domain"],topic="",prompt=x["prompt"],
            options=json.dumps(x["options"],ensure_ascii=False),answer=x["answer"],explanation=x["explanation"],
            source=x["source"],difficulty=x["difficulty"],approved=True,kind=x.get("kind","mc"),structure=json.dumps(x.get("structure",{}),ensure_ascii=False),pilot=x.get("pilot",False),integrated_pilot=x.get("integrated_pilot",False)))
        added_q+=1
    for x in DATA["terms"]:
        if s.get(Glossary,x["id"]): continue
        s.add(Glossary(id=x["id"],exam=x["exam"],domain=x["domain"],term=x["term"],definition=x["definition"]))
        added_g+=1
    s.commit()
print(f"Legacy import complete: {added_q} questions, {added_g} glossary terms added (existing IDs skipped).")
