import { useEffect, useMemo, useState } from "react";

type Kind = "mc" | "ordering" | "matching" | "case";
type Question = {
  id:string; exam:string; domain:string; topic:string; prompt:string; options:any[];
  answer:string; explanation:string; source:string; difficulty:number; approved:boolean;
  kind:Kind; structure:any; pilot?:boolean; integrated_pilot?:boolean; unscored?:boolean;
};
type Memo = {id:string;question_id?:string|null;term:string;body:string;category:string;metadata:any;created_at:string;updated_at:string};
type AttemptResult = {question:Question;answer:any;correct:boolean|null;explanation?:string;unscored?:boolean};
type Page = "dashboard"|"practice"|"mock"|"integrated"|"endless"|"quiz"|"questions"|"editor"|"import"|"glossary"|"notes"|"history"|"sessions";
const API="http://127.0.0.1:8000/api";
async function request<T>(path:string,init?:RequestInit):Promise<T>{
  const r=await fetch(API+path,{headers:{"Content-Type":"application/json",...(init?.headers||{})},...init});
  if(!r.ok){let message=await r.text();try{message=JSON.parse(message).detail||message}catch{}throw new Error(message)}
  return r.json();
}
const shuffle=<T,>(a:T[])=>{const x=[...a];for(let i=x.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[x[i],x[j]]=[x[j],x[i]]}return x};
const legacyHash=(value:string)=>{let h=5381;for(let i=0;i<value.length;i++)h=((h<<5)+h+value.charCodeAt(i))|0;return (h>>>0).toString(36)};
const domainKey=(q:Question)=>{
  const s=(q.domain+" "+q.topic+" "+q.prompt).toLowerCase();
  if(/機械学習|評価指標|データ基盤|手法・指標/.test(s))return 1;
  if(/生成ai|プロンプト|rag|トークン|ハルシネーション/.test(s))return 2;
  if(/aws ai|bedrock|sagemaker|基盤モデル|推論|エージェント/.test(s))return 3;
  if(/clarify|公平|バイアス|説明可能|透明性|モデルカード|責任あるai/.test(s))return 4;
  if(/ガバナンス|セキュリティ|guardrail|iam|暗号|個人情報|コンプライアンス/.test(s))return 5;
  return 0;
};
const labels:Record<string,string>={dashboard:"ダッシュボード",practice:"範囲別演習",mock:"模擬試験",integrated:"統合模擬試験",endless:"無限連鎖",questions:"問題バンク",editor:"問題作成",import:"AI・JSON取り込み",glossary:"用語検索",notes:"間違いノート・メモ",history:"解答履歴",sessions:"受験履歴",quiz:"演習中"};
const emptyDraft={exam:"A",domain:"生成AI",topic:"",prompt:"",options:"",answer:"",explanation:"",difficulty:2,kind:"mc" as Kind,items:"",pairs:"",scenario:"",subquestions:""};
export default function App(){
  const [page,setPage]=useState<Page>("dashboard");
  const [questions,setQuestions]=useState<Question[]>([]);
  const [glossary,setGlossary]=useState<any[]>([]);
  const [memos,setMemos]=useState<Memo[]>([]);
  const [mistakes,setMistakes]=useState<any[]>([]);
  const [due,setDue]=useState<Question[]>([]);
  const [history,setHistory]=useState<any[]>([]);
  const [sessions,setSessions]=useState<any[]>([]);
  const [stats,setStats]=useState<any>({questions:0,attempts:0,correct:0,accuracy:0});
  const [legacy,setLegacy]=useState<any>({imported:false}),[legacyArchive,setLegacyArchive]=useState<any>({imported:false,data:{}});
  const [loading,setLoading]=useState(true),[error,setError]=useState(""),[toast,setToast]=useState("");
  const [exam,setExam]=useState("A"),[domain,setDomain]=useState("すべて"),[selectedDomains,setSelectedDomains]=useState<string[]>([]),[search,setSearch]=useState("");
  const [count,setCount]=useState(20),[feedbackEnabled,setFeedbackEnabled]=useState(true),[sourceFilter,setSourceFilter]=useState("all"),[practiceSource,setPracticeSource]=useState("all"),[mockSource,setMockSource]=useState("all");
  const [quiz,setQuiz]=useState<Question[]>([]),[quizMode,setQuizMode]=useState("practice"),[quizIndex,setQuizIndex]=useState(0);
  const [currentAnswer,setCurrentAnswer]=useState<any>(""),[feedback,setFeedback]=useState<any>(null),[records,setRecords]=useState<AttemptResult[]>([]);
  const [sessionId,setSessionId]=useState<string|null>(null),[resultView,setResultView]=useState<AttemptResult[]|null>(null);
  const [draft,setDraft]=useState(emptyDraft),[editingId,setEditingId]=useState<string|null>(null);
  const [memoText,setMemoText]=useState(""),[memoTerm,setMemoTerm]=useState(""),[memoQuery,setMemoQuery]=useState("");
  const [glossaryQuery,setGlossaryQuery]=useState("");
  const [aiPrompt,setAiPrompt]=useState("AWS AIFの実務シナリオ型問題を、選択肢と詳しい解説付きで作成してください。");
  const [aiCount,setAiCount]=useState(5),[aiDomain,setAiDomain]=useState("生成AI"),[aiKinds,setAiKinds]=useState<Kind[]>(["mc"]),[aiBusy,setAiBusy]=useState(false);
  const [unscoredCount,setUnscoredCount]=useState(15);
  const [legacyStatus,setLegacyStatus]=useState<any>(null);

  function notify(s:string){setToast(s);window.setTimeout(()=>setToast(""),3500)}
  async function refresh(){
    setLoading(true);
    try{
      const [q,s,d,m,g,h,se,l,la]=await Promise.all([
        request<Question[]>("/questions/full?limit=2000"),request<any>("/stats"),request<Question[]>("/review/queue?exam=all&limit=500"),
        request<any[]>("/mistakes"),request<any[]>("/glossary?limit=2000"),request<any[]>("/history?limit=500"),
        request<any[]>("/sessions?limit=200"),request<any>("/legacy/status"),request<any>("/legacy/archive")
      ]);
      setQuestions(q);setStats(s);setDue(d);setMistakes(m);setGlossary(g);setHistory(h);setSessions(se);setLegacy(l);setLegacyStatus(l);setLegacyArchive(la);
      setMemos(await request<Memo[]>("/memos?limit=1000"));setError("");
    }catch(e:any){setError("APIに接続できません。backendが起動しているか確認してください。 "+e.message)}
    finally{setLoading(false)}
  }
  useEffect(()=>{refresh()},[]);
  useEffect(()=>{
    if(!current)return;
    if(current.kind==="ordering")setCurrentAnswer(shuffle((current.structure.items||[]).map((_:any,i:number)=>i)));
    else if(current.kind==="matching"||current.kind==="case")setCurrentAnswer({});
    else setCurrentAnswer("");
  },[quizIndex,quiz]);
  const domains=useMemo(()=>Array.from(new Set(questions.filter(q=>exam==="all"||q.exam===exam).map(q=>q.domain).filter(Boolean))).sort(),[questions,exam]);
  const filtered=useMemo(()=>questions.filter(q=>(exam==="all"||q.exam===exam)&&(domain==="すべて"||q.domain===domain)&&
    (!search||[q.prompt,q.domain,q.topic,q.explanation,...q.options.map(x=>typeof x==="string"?x:x.label||"")].join(" ").toLowerCase().includes(search.toLowerCase()))&&
    (sourceFilter==="all"||(sourceFilter==="legacy"&&q.source.startsWith("legacy")&&q.source!=="legacy-integrated")||(sourceFilter==="integrated"&&q.source==="legacy-integrated")||(sourceFilter==="generated"&&q.source==="glossary-generated")||(sourceFilter==="manual"&&q.source==="manual")||(sourceFilter==="ai"&&(q.source==="ai-generated"||q.source==="external-ai")))),[questions,exam,domain,search,sourceFilter]);
  const current=quiz[quizIndex];
  const dueCount=due.filter(q=>exam==="all"||q.exam===exam).length;

  function go(p:Page){if(["practice","mock","integrated","endless"].includes(p)){setExam("A");setDomain("すべて");setSelectedDomains([])}setPage(p);setError("");setResultView(null)}
  async function makePool(e:string,d:string,includeIntegrated=false){
    const generated=await request<Question[]>("/practice/glossary?exam="+encodeURIComponent(e)+"&domain="+encodeURIComponent(d==="すべて"?"":d),{method:"POST"});
    const base=questions.filter(q=>q.approved&&(includeIntegrated||q.source!=="legacy-integrated")&&(e==="all"||q.exam===e)&&(d==="すべて"||q.domain===d));
    const map=new Map<string,Question>();base.concat(generated).forEach(q=>map.set(q.id,q));
    return Array.from(map.values());
  }
  async function beginSession(mode:string,list:Question[],config:any,fb:boolean){
    if(!list.length){notify("出題できる問題がありません。条件を変えてください。");return}
    try{
      const s=await request<any>("/sessions",{method:"POST",body:JSON.stringify({mode,exam:config.exam||"A",config,question_ids:list.map(q=>q.id)})});
      setSessionId(s.id);setQuiz(list);setQuizMode(mode);setQuizIndex(0);setCurrentAnswer("");setFeedback(null);setRecords([]);setResultView(null);setFeedbackEnabled(fb);setPage("quiz");
    }catch(e:any){notify("演習を開始できません: "+e.message)}
  }
  async function startPractice(){
    try{
      let pool=await makePool("A","すべて");
      if(!pool.length)pool=questions.filter(q=>q.approved&&q.exam==="A"&&q.source!=="legacy-integrated");
      const dueIds=new Set(due.filter(q=>q.exam==="A").map(q=>q.id));
      const domainPool=pool.filter(q=>selectedDomains.length===0||selectedDomains.includes(q.domain));const sourcePool=domainPool.filter(q=>practiceSource==="all"||(practiceSource==="terms"&&q.source==="glossary-generated")||(practiceSource==="original"&&q.source!=="glossary-generated"));const duePool=shuffle(sourcePool.filter(q=>dueIds.has(q.id)));const freshPool=shuffle(sourcePool.filter(q=>!dueIds.has(q.id)));const selected=duePool.concat(freshPool).slice(0,count);if(selected.length<count)notify("条件に合う問題は"+selected.length+"件です。");
      await beginSession("practice",selected,{domain:selectedDomains,prioritizeDue:true,count:selected.length},true);
    }catch(e:any){notify(e.message)}
  }
  async function startMock(){
    try{
      const pool=await makePool("A","すべて");
      const eligible=pool.filter(q=>q.exam==="A"&&q.approved&&(selectedDomains.length===0||selectedDomains.includes(q.domain))&&(mockSource==="all"||(mockSource==="terms"&&q.source==="glossary-generated")||(mockSource==="original"&&q.source!=="glossary-generated")));const selected=shuffle(eligible).slice(0,count);if(selected.length<count)notify("条件に合う問題は"+selected.length+"件です。");
      await beginSession("mock",selected,{domain:selectedDomains,count:count,source:mockSource,passLine:70},feedbackEnabled);
    }catch(e:any){notify(e.message)}
  }
  async function startIntegrated(){
    try{
      setExam("A");const pool=await makePool("A","すべて",true);const quotas=[10,12,14,7,7],scored:Question[]=[];
      const recentIds=new Set<string>(sessions.filter(s=>s.mode==="integrated").slice(0,2).flatMap(s=>s.question_ids||[]));
      const legacyHistory=new Set<string>(Array.isArray(legacyArchive.data?.aws_intHist)?legacyArchive.data.aws_intHist:[]);
      const isRecent=(q:Question)=>recentIds.has(q.id)||legacyHistory.has(q.source==="glossary-generated"?"t:"+q.exam+":"+q.topic:"q:"+legacyHash(q.prompt));
      const tier=(q:Question)=>q.source==="legacy-integrated"?0:q.source==="glossary-generated"?2:1;
      const preferred=(items:Question[])=>{
        const fresh=shuffle(items.filter(q=>!isRecent(q))).sort((a,b)=>tier(a)-tier(b));
        const recent=shuffle(items.filter(q=>isRecent(q))).sort((a,b)=>tier(a)-tier(b));
        return fresh.concat(recent);
      };
      for(let k=1;k<=5;k++){
        const group=pool.filter(q=>!q.pilot&&!q.integrated_pilot&&domainKey(q)===k&&!scored.some(x=>x.id===q.id));
        scored.push(...preferred(group).slice(0,quotas[k-1]));
      }
      if(scored.length<50){
        const used=new Set(scored.map(q=>q.id));
        const fallback=pool.filter(q=>!q.pilot&&!q.integrated_pilot&&!used.has(q.id));
        scored.push(...preferred(fallback).slice(0,50-scored.length));
      }
      if(scored.length<50){notify("統合模擬試験に必要な採点対象50問がありません。現在: "+scored.length+"問");return}
      const used=new Set(scored.map(q=>q.id));
      const pilotPool=pool.filter(q=>(q.pilot||q.integrated_pilot)&&!used.has(q.id));
      let pilots=preferred(pilotPool).slice(0,unscoredCount);
      if(pilots.length<unscoredCount){
        const usedAll=new Set(scored.concat(pilots).map(q=>q.id));
        pilots=pilots.concat(preferred(pool.filter(q=>!usedAll.has(q.id))).slice(0,unscoredCount-pilots.length));
      }
      const list=shuffle(scored.slice(0,50).concat(pilots).map(q=>({...q,unscored:pilots.some(p=>p.id===q.id)})));
      await beginSession("integrated",list,{scored:50,unscored:pilots.length,domainQuota:quotas,passScore:700,avoidRecentSessions:2},feedbackEnabled);
    }catch(e:any){notify("統合模擬試験を準備できません: "+e.message)}
  }
  async function startEndless(){
    try{const pool=await makePool("A","すべて");const selected=shuffle(pool.filter(q=>q.exam==="A"&&q.approved&&(selectedDomains.length===0||selectedDomains.includes(q.domain))));await beginSession("endless",selected,{endless:true,domain:selectedDomains},true)}
    catch(e:any){notify(e.message)}
  }
  async function startReview(e:string=exam){
    const selected=shuffle(due.filter(q=>q.exam==="A"&&(selectedDomains.length===0||selectedDomains.includes(q.domain)))).slice(0,count);
    await beginSession("review",selected,{reviewQueue:true,count:selected.length,exam:e},true);
  }
  function answerComplete(q:Question,a:any){
    if(q.kind==="ordering")return Array.isArray(a)&&a.length===q.structure.items.length;
    if(q.kind==="matching")return q.structure.pairs.every((p:any)=>a&&a[p.left]);
    if(q.kind==="case")return q.structure.subquestions.every((_:any,i:number)=>a&&a[String(i)]);
    return typeof a==="string"&&a.length>0;
  }
  async function submitAnswer(){
    if(!current||!answerComplete(current,currentAnswer))return;
    try{
      let result:any={correct:null,answer:current.answer,explanation:current.explanation};
      if(!(current.unscored||current.pilot))result=await request<any>("/questions/"+current.id+"/attempt",{method:"POST",body:JSON.stringify({user_answer:currentAnswer,session_id:sessionId})});
      const record:AttemptResult={question:current,answer:currentAnswer,correct:(current.unscored||current.pilot)?null:!!result.correct,explanation:result.explanation,unscored:!!(current.unscored||current.pilot)};
      setRecords(prev=>prev.concat(record));setFeedback(result);
      await refresh();
    }catch(e:any){notify("回答を保存できません: "+e.message)}
  }
  async function finishQuiz(finalRecords:AttemptResult[]){
    const scored=finalRecords.filter(x=>!x.unscored&&!x.question.pilot&&x.correct!==null),correct=scored.filter(x=>x.correct).length;
    if(sessionId){try{await request("/sessions/"+sessionId+"/complete",{method:"PATCH",body:JSON.stringify({total:scored.length,correct,score:scored.length?(quizMode==="integrated"?Math.round(100+900*correct/scored.length):Math.round(correct/scored.length*100)):0})})}catch{}}
    setResultView(finalRecords);setFeedback(null);setPage("quiz");await refresh();
  }
  async function nextQuestion(){
    if(!feedback)return;
    if(quizMode==="endless"&&quizIndex>=quiz.length-1){
      const next=shuffle(quiz);setQuiz(next);setQuizIndex(0);setCurrentAnswer("");setFeedback(null);notify("問題を一巡したので、順番を入れ替えて続けます。");return;
    }
    if(quizIndex>=quiz.length-1){await finishQuiz(records);return}
    setQuizIndex(x=>x+1);setCurrentAnswer("");setFeedback(null);
  }
  function stopEndless(){finishQuiz(records)}
  function retryWrong(){
    if(!resultView)return;const wrong=resultView.filter(x=>!x.unscored&&!x.correct).map(x=>x.question);
    if(wrong.length)beginSession("retry",shuffle(wrong),{retry:true},true);else notify("間違えた問題はありません。");
  }
  function answerDisplay(r:AttemptResult){
    const q=r.question,a=r.answer;
    if(q.kind==="ordering"&&Array.isArray(a))return a.map((n:number)=>q.structure.items[n]).join(" → ");
    if(q.kind==="matching"&&a)return (q.structure.pairs||[]).map((p:any)=>p.left+" ⇔ "+a[p.left]).join(" / ");
    if(q.kind==="case"&&a)return (q.structure.subquestions||[]).map((s:any,i:number)=>(i+1)+". "+s.prompt+" → "+a[String(i)]).join(" / ");
    return String(a??"未回答");
  }
  function correctDisplay(q:Question){
    if(q.kind==="ordering")return (q.structure.items||[]).join(" → ");
    if(q.kind==="matching")return (q.structure.pairs||[]).map((p:any)=>p.left+" ⇔ "+p.right).join(" / ");
    if(q.kind==="case")return (q.structure.subquestions||[]).map((s:any,i:number)=>(i+1)+". "+s.answer).join(" / ");
    return q.answer;
  }
  function domainSummary(rows:AttemptResult[]){
    const map:Record<string,{ok:number;total:number}>={};
    rows.filter(x=>!x.unscored&&x.correct!==null).forEach(x=>{const key=x.question.domain||"その他";map[key]=map[key]||{ok:0,total:0};map[key].total++;if(x.correct)map[key].ok++});
    return Object.entries(map).map(([name,v])=>({name,ok:v.ok,total:v.total,rate:Math.round(v.ok/v.total*100)}));
  }

  async function saveDraft(){
    try{
      let kind=draft.kind,structure:any={},options=draft.options.split("\n").map(x=>x.trim()).filter(Boolean),answer=draft.answer;
      if(kind==="ordering"){const items=draft.items.split("\n").map(x=>x.trim()).filter(Boolean);structure={items,correct_order:items.map((_:string,i:number)=>i)};options=[];answer="ordering"}
      if(kind==="matching"){const pairs=draft.pairs.split("\n").map(x=>x.split("=>").map(y=>y.trim())).filter(x=>x.length===2&&x[0]&&x[1]).map(x=>({left:x[0],right:x[1]}));structure={pairs};options=[];answer="matching"}
      if(kind==="case"){structure={scenario:draft.scenario,subquestions:JSON.parse(draft.subquestions||"[]")};options=[];answer="case"}
      const payload={exam:draft.exam,domain:draft.domain,topic:draft.topic,prompt:draft.prompt,options,answer,explanation:draft.explanation,difficulty:draft.difficulty,kind,structure,source:"manual",approved:false};
      if(!draft.prompt.trim())throw new Error("問題文は必須です");
      if(editingId){await request("/questions/"+editingId+"/full",{method:"PUT",body:JSON.stringify(payload)});notify("問題を更新しました。承認状態は内容確認後に設定してください。")}
      else{await request("/questions/full",{method:"POST",body:JSON.stringify(payload)});notify("問題を下書き保存しました。")}
      setDraft(emptyDraft);setEditingId(null);await refresh();setPage("questions");
    }catch(e:any){notify("保存できません: "+e.message)}
  }
  function editQuestion(q:Question){
    setEditingId(q.id);setDraft({...emptyDraft,exam:q.exam,domain:q.domain,topic:q.topic,prompt:q.prompt,options:q.options.map(x=>typeof x==="string"?x:x.label).join("\n"),answer:q.answer,explanation:q.explanation,difficulty:q.difficulty,kind:q.kind||"mc",
      items:(q.structure?.items||[]).join("\n"),pairs:(q.structure?.pairs||[]).map((p:any)=>p.left+" => "+p.right).join("\n"),scenario:q.structure?.scenario||"",subquestions:JSON.stringify(q.structure?.subquestions||[],null,2)});
    setPage("editor");
  }
  async function approve(q:Question){try{await request("/questions/"+q.id,{method:"PATCH",body:JSON.stringify({approved:!q.approved})});await refresh();notify(q.approved?"承認を解除しました":"問題を承認しました")}catch(e:any){notify(e.message)}}
  async function removeQuestion(q:Question){if(!window.confirm("この問題と関連する解答履歴を削除しますか？"))return;try{await request("/questions/"+q.id,{method:"DELETE"});await refresh();notify("問題を削除しました")}catch(e:any){notify(e.message)}}
  async function importFile(file:File){
    try{
      const obj=JSON.parse(await file.text());
      if(obj.format==="aws-study-full-backup"){const r=await request<any>("/backup/import",{method:"POST",body:JSON.stringify(obj)});notify("バックアップ復元: "+JSON.stringify(r.imported));await refresh();return}
      if(obj.format==="aws-study-legacy-backup"){const r=await request<any>("/legacy/import",{method:"POST",body:JSON.stringify(obj)});notify("旧版データを保存・移行: "+JSON.stringify(r.migrated));await refresh();return}
      const items=Array.isArray(obj)?obj:obj.questions||obj.items;if(!Array.isArray(items))throw new Error("questions配列がありません");
      const normalized=items.map((x:any)=>{
        let kind=x.kind||"mc",structure=x.structure||{};
        if(x.t==="ord"||x.t==="o"){kind="ordering";structure={items:x.s||[],correct_order:(x.s||[]).map((_:any,i:number)=>i)}}
        if(x.t==="mat"||x.t==="m"){kind="matching";structure={pairs:(x.p||[]).map((p:any)=>Array.isArray(p)?{left:p[0],right:p[1]}:p)}}
        if(x.t==="case"||(x.qs&&x.sc)){kind="case";structure={scenario:x.sc||x.structure?.scenario,subquestions:(x.qs||x.structure?.subquestions||[]).map((y:any)=>({prompt:y.prompt||y.q,options:y.options||(y.w?[y.answer||y.a,...y.w]:[]),answer:y.answer||y.a,explanation:y.explanation||y.x||"",unscored:!!y.u}))}}
        const options=x.options||(x.w?[x.answer||x.a,...x.w]:[]);
        return {...x,exam:x.exam||"A",domain:x.domain||x.category||"",topic:x.topic||"",prompt:x.prompt||x.q,options,answer:x.answer||x.a||kind,explanation:x.explanation||x.x||"",kind,structure,source:"external-ai",approved:false,pilot:!!x.u,integrated_pilot:!!(x.h||x.u)};
      });
      const r=await request<any>("/questions/import",{method:"POST",body:JSON.stringify({questions:normalized})});
      await refresh();notify("取り込み "+r.created.length+"件 / 重複・既存 "+r.skipped_duplicates.length+"件。すべて未承認です。");
    }catch(e:any){notify("取り込み失敗: "+e.message)}
  }
  async function exportBackup(){
    try{const data=await request<any>("/backup");const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="aws-study-full-backup.json";a.click();URL.revokeObjectURL(url)}
    catch(e:any){notify(e.message)}
  }
  async function generateAI(){
    setAiBusy(true);
    try{const r=await request<any>("/ai/generate",{method:"POST",body:JSON.stringify({prompt:aiPrompt,count:aiCount,exam:"A",domain:aiDomain,kinds:aiKinds})});
      const saved=await request<any>("/questions/import",{method:"POST",body:JSON.stringify({questions:r.questions})});await refresh();notify("AI生成 "+saved.created.length+"件。すべて未承認で保存しました。")}
    catch(e:any){notify("AI生成エラー: "+e.message)}finally{setAiBusy(false)}
  }
  async function saveMemo(){
    if(!memoText.trim()){notify("メモを入力してください");return}
    try{await request("/memos",{method:"POST",body:JSON.stringify({term:memoTerm,body:memoText,category:"memo",metadata:{}})});setMemoText("");setMemoTerm("");setMemos(await request<Memo[]>("/memos?limit=1000"));notify("メモを保存しました")}
    catch(e:any){notify(e.message)}
  }
  function exportNotes(){
    const body=memos.map(m=>"## "+(m.term||m.category)+"\n"+m.body).join("\n\n");
    const url=URL.createObjectURL(new Blob([body],{type:"text/markdown;charset=utf-8"}));
    const a=document.createElement("a");a.href=url;a.download="aws-study-notes.md";a.click();URL.revokeObjectURL(url);
  }
  async function deleteMemo(m:Memo){if(!window.confirm("このメモを削除しますか？"))return;await request("/memos/"+m.id,{method:"DELETE"});setMemos(await request<Memo[]>("/memos?limit=1000"))}
  async function editMemo(m:Memo){const body=window.prompt("メモ内容を編集",m.body);if(body===null)return;await request("/memos/"+m.id,{method:"PUT",body:JSON.stringify({body})});setMemos(await request<Memo[]>("/memos?limit=1000"));notify("メモを更新しました")}
  async function addMemoToGlossary(m:Memo){
    let term=m.term.trim(),definition=m.body.trim();
    if(!term){const match=m.body.match(/^(.+?)(?:→|=>|:|：)\s*(.+)$/s);if(!match){notify("関連用語を入力するか、「用語→説明」の形式でメモを書いてください");return}term=match[1].trim();definition=match[2].trim()}
    try{await request("/glossary",{method:"POST",body:JSON.stringify({exam:"A",domain:"ユーザー追加",term,definition})});await refresh();notify("用語集に登録しました")}
    catch(e:any){notify(e.message)}
  }
  const navGroups:[string,Page,string][]=[
    ["学習","dashboard","ダッシュボード"],["学習","practice","範囲別演習"],["試験","mock","模擬試験"],["試験","integrated","統合模擬試験"],["学習","endless","無限連鎖"],["管理","questions","問題バンク"],["管理","editor","問題作成"],["管理","import","AI・JSON取り込み"],["学習","glossary","用語検索"],["学習","notes","間違いノート・メモ"],["記録","history","解答履歴"],["記録","sessions","受験履歴"]
  ];
  const navButton=(id:Page,label:string)=><button className={page===id?"active":""} onClick={()=>go(id)} key={id}>{label}</button>;

  function renderQuestion(q:Question,answer:any,setAnswer:(x:any)=>void){
    if(q.kind==="ordering"){
      const items=q.structure?.items||[];
      const order=Array.isArray(answer)&&answer.length===items.length?answer:shuffle(items.map((_:any,i:number)=>i));
      return <div className="answer-structure"><p>正しい順番になるように並べ替えてください。</p>{order.map((n:number,i:number)=><div className="order-row" key={n}><span>{i+1}. {items[n]}</span><button disabled={i===0} onClick={()=>{const a=[...order];[a[i-1],a[i]]=[a[i],a[i-1]];setAnswer(a)}}>↑</button><button disabled={i===order.length-1} onClick={()=>{const a=[...order];[a[i+1],a[i]]=[a[i],a[i+1]];setAnswer(a)}}>↓</button></div>)}</div>
    }
    if(q.kind==="matching"){
      const pairs=q.structure?.pairs||[],rights=pairs.map((p:any)=>p.right);
      return <div className="answer-structure"><p>左右の項目を正しく組み合わせてください。</p>{pairs.map((p:any)=><label className="match-row" key={p.left}>{p.left}<select value={answer?.[p.left]||""} onChange={e=>setAnswer({...answer,[p.left]:e.target.value})}><option value="">選択してください</option>{rights.map((r:string)=><option key={r}>{r}</option>)}</select></label>)}</div>
    }
    if(q.kind==="case"){
      const st=q.structure||{};
      return <div className="case-box"><div className="scenario">{st.scenario}</div>{(st.subquestions||[]).map((sub:any,i:number)=><div className="case-sub" key={i}><b>{i+1}. {sub.prompt}</b>{(sub.options||[]).map((o:any,j:number)=>{const v=typeof o==="string"?o:o.value||o.label;return <label className="choice-row" key={j}><input type="radio" name={"case-"+q.id+"-"+i} checked={answer?.[String(i)]===v} onChange={()=>setAnswer({...answer,[String(i)]:v})}/>{String.fromCharCode(65+j)}. {typeof o==="string"?o:o.label}</label>})}</div>)}</div>
    }
    return <div className="choice-list">{q.options.map((o:any,i:number)=>{const v=typeof o==="string"?o:o.value||o.label;return <label className={"choice-row "+(answer===v?"selected":"")} key={i}><input type="radio" name={"q-"+q.id} checked={answer===v} onChange={()=>setAnswer(v)}/>{String.fromCharCode(65+i)}. {typeof o==="string"?o:o.label}</label>})}</div>
  }

  if(resultView){
    const scored=resultView.filter(x=>!x.unscored&&x.correct!==null),ok=scored.filter(x=>x.correct).length,rate=scored.length?Math.round(ok/scored.length*100):0;
    return <div className="shell"><aside><div className="brand">☁ AWS Study<span>WORKBENCH</span></div>{navGroups.map(x=>navButton(x[1],x[2]))}</aside><main><header><div><small>RESULT</small><h1>演習結果</h1></div><button onClick={()=>{setResultView(null);go("dashboard")}}>ダッシュボードへ</button></header>
      <section className="result-hero"><strong>{quizMode==="integrated"?Math.round(100+900*ok/Math.max(1,scored.length))+" / 1000":rate+"%"}</strong><p>{ok} / {scored.length}問正解　{resultView.filter(x=>x.unscored).length}問は採点対象外</p><b>{quizMode==="integrated"?(ok/Math.max(1,scored.length)>=.667?"合格目安をクリア":"合格目安に未達"):quizMode==="mock"?(rate>=70?"70%の目安をクリア":"70%の目安に未達"):"演習結果"}</b><small>統合模試の換算点は学習用の簡易目安で、AWS公式の採点方式ではありません。</small></section>
      <section className="panel"><h3>分野別の結果</h3>{domainSummary(resultView).map(x=><div className="domain-result" key={x.name}><span>{x.name}</span><b>{x.ok}/{x.total} ({x.rate}%)</b><div className="bar"><i style={{width:x.rate+"%"}}/></div></div>)}</section>
      <section className="panel"><h3>回答の振り返り</h3>{resultView.map((r,i)=><article className="review-row" key={r.question.id}><b>{i+1}. {r.question.prompt}</b><span>{r.unscored?"採点対象外":r.correct?"正解":"不正解"}</span><p>あなたの回答: {answerDisplay(r)}</p><p>正解: {correctDisplay(r.question)}</p><p>解説: {r.explanation||r.question.explanation}</p></article>)}</section>
      <button className="primary" onClick={retryWrong}>間違えた問題だけ再挑戦</button> <button onClick={()=>{setResultView(null);go("dashboard")}}>終了</button>
    </main></div>
  }

  return <div className="shell">
    <aside><div className="brand">☁ AWS Study<span>WORKBENCH / AIF FIRST</span></div>
      <div className="nav-caption">LEARNING</div>{navGroups.filter(x=>x[0]==="学習").map(x=>navButton(x[1],x[2]))}
      <div className="nav-caption">EXAMS</div>{navGroups.filter(x=>x[0]==="試験").map(x=>navButton(x[1],x[2]))}
      <div className="nav-caption">MANAGEMENT</div>{navGroups.filter(x=>x[0]==="管理").map(x=>navButton(x[1],x[2]))}
      <div className="nav-caption">RECORDS</div>{navGroups.filter(x=>x[0]==="記録").map(x=>navButton(x[1],x[2]))}
      <div className="sidefoot">AIF合格を優先 / MLAデータ保持<br/>ローカル学習環境</div>
    </aside>
    <main><header><div><small>LEARNING CONSOLE / AWS CERTIFICATION</small><h1>{labels[page]}</h1></div><button className="ghost" onClick={exportBackup}>↓ 全データバックアップ</button></header>
      {error&&<div className="alert">{error}<button onClick={refresh}>再接続</button></div>}
      {loading?<section className="panel">データを読み込んでいます…</section>:<>
        {page==="dashboard"&&<><div className="hero"><div><span className="eyebrow">YOUR LEARNING, YOUR PACE</span><h2>AWS AIF 合格に向けて。</h2><p>問題を解き、間違いを記録し、理解度に合わせて復習。MLAのデータも保持できます。</p><button className="primary" onClick={()=>go("practice")}>学習を始める →</button></div><div className="heroicon">AIF<span>01</span></div></div>
          <section className="metrics"><article><small>登録問題</small><strong>{stats.questions}</strong><em>承認済み {stats.approved||0}</em></article><article><small>累計解答</small><strong>{stats.attempts}</strong><em>{stats.correct}問正解</em></article><article><small>正答率</small><strong>{stats.accuracy}%</strong><em>全期間</em></article><article><small>復習待ち</small><strong>{dueCount}</strong><em>今すぐ復習できる問題</em></article></section>
          <div className="quick-grid"><button className="quick" onClick={()=>go("practice")}><b>範囲別演習</b><span>分野を選んで弱点を補強</span></button><button className="quick" onClick={()=>go("mock")}><b>模擬試験</b><span>50問・100問の試験形式</span></button><button className="quick" onClick={()=>go("integrated")}><b>統合模擬試験</b><span>分野配分を意識した65問（採点50問＋調査問題15問）</span></button><button className="quick" onClick={()=>go("endless")}><b>無限連鎖</b><span>止めるまで演習を継続</span></button></div>
          <div className="columns"><section className="panel"><h3>今日の復習</h3><p>{dueCount}問が復習対象です。正解が続くほど間隔を延ばし、間違えた問題は短い間隔で再出題します。</p><button className="primary" onClick={()=>{setExam("A");startReview("A")}}>復習を開始</button></section><section className="panel"><h3>データの安全性</h3><p>旧版データの移行状態: {legacy.imported?"移行データあり":"未取り込み"}。元データはアーカイブにも保持されます。</p><button onClick={()=>go("import")}>データを取り込む</button></section></div>
        </>}
        {page==="practice"&&<section className="panel form"><h3>範囲別演習</h3><p>用語集から「用語→説明」「説明→用語」の2方向の問題を生成し、承認済みのオリジナル問題と組み合わせます。</p><label>学習対象<input value="AWS AIF（AIF合格を優先）" readOnly/></label><div className="domain-checks"><b>出題分野（複数選択可）</b><label><input type="checkbox" checked={selectedDomains.length===0} onChange={()=>setSelectedDomains([])}/>全分野</label>{domains.map(x=><label key={x}><input type="checkbox" checked={selectedDomains.includes(x)} onChange={e=>setSelectedDomains(e.target.checked?selectedDomains.concat(x):selectedDomains.filter(v=>v!==x))}/>{x}</label>)}</div><label>出題元<select value={practiceSource} onChange={e=>setPracticeSource(e.target.value)}><option value="all">用語＋オリジナル</option><option value="terms">用語から生成した問題</option><option value="original">オリジナル問題のみ</option></select></label><label>出題数<select value={count} onChange={e=>setCount(+e.target.value)}>{[10,20,30,50,100].map(n=><option key={n} value={n}>{n}問</option>)}</select></label><button className="primary" onClick={startPractice}>範囲別演習を開始</button></section>}
        {page==="mock"&&<section className="panel form"><h3>模擬試験</h3><p>本番を想定し、最後にまとめて採点するモードも選べます。</p><label>学習対象<input value="AWS AIF（AIF合格を優先）" readOnly/></label><div className="domain-checks"><b>出題分野（複数選択可）</b><label><input type="checkbox" checked={selectedDomains.length===0} onChange={()=>setSelectedDomains([])}/>全分野</label>{domains.map(x=><label key={x}><input type="checkbox" checked={selectedDomains.includes(x)} onChange={e=>setSelectedDomains(e.target.checked?selectedDomains.concat(x):selectedDomains.filter(v=>v!==x))}/>{x}</label>)}</div><label>問題数<select value={count} onChange={e=>setCount(+e.target.value)}><option value={50}>50問</option><option value={100}>100問</option><option value={20}>20問（短縮）</option></select></label><label>出題元<select value={mockSource} onChange={e=>setMockSource(e.target.value)}><option value="all">用語＋オリジナル</option><option value="terms">用語から生成</option><option value="original">オリジナル問題のみ</option></select></label><label>採点方法<select value={feedbackEnabled?"immediate":"final"} onChange={e=>setFeedbackEnabled(e.target.value==="immediate")}><option value="immediate">1問ごとに正誤・解説を表示</option><option value="final">最後にまとめて採点</option></select></label><button className="primary" onClick={startMock}>模擬試験を開始</button></section>}
        {page==="integrated"&&<section className="panel form"><h3>AIF 統合模擬試験</h3><p>旧版の出題配分を引き継ぎ、採点対象は50問（10・12・14・7・7問）、調査用15問は採点対象外です。合計65問を出題し、直近2回の統合模試と同じ問題をできるだけ避けます。</p><div className="quota-grid">{["AIとMLの基礎 10","GenAIの基礎 12","基盤モデルの応用 14","責任あるAI 7","セキュリティ・ガバナンス 7"].map(x=><span key={x}>{x}</span>)}</div><p className="muted">調査問題: 15問（採点対象外）</p><label>採点方法<select value={feedbackEnabled?"immediate":"final"} onChange={e=>setFeedbackEnabled(e.target.value==="immediate")}><option value="immediate">1問ごとに正誤・解説を表示</option><option value="final">最後にまとめて採点</option></select></label><button className="primary" onClick={startIntegrated}>統合模擬試験を開始</button></section>}
        {page==="endless"&&<section className="panel form"><h3>無限連鎖モード</h3><p>選択した試験・分野の承認済み問題を一巡し、順番を入れ替えて繰り返します。終了ボタンを押すまで続きます。</p><label>学習対象<input value="AWS AIF" readOnly/></label><div className="domain-checks"><b>出題分野（複数選択可）</b><label><input type="checkbox" checked={selectedDomains.length===0} onChange={()=>setSelectedDomains([])}/>全分野</label>{domains.map(x=><label key={x}><input type="checkbox" checked={selectedDomains.includes(x)} onChange={e=>setSelectedDomains(e.target.checked?selectedDomains.concat(x):selectedDomains.filter(v=>v!==x))}/>{x}</label>)}</div><button className="primary" onClick={startEndless}>無限連鎖を開始</button></section>}
        {page==="quiz"&&current&&<section className="panel quiz"><div className="progress">{quizMode.toUpperCase()} / QUESTION {quizIndex+1} / {quiz.length}</div><div className="bar"><i style={{width:((quizIndex+1)/quiz.length*100)+"%"}}/></div><p className="tag">{current.exam==="A"?"AIF":"MLA"} / {current.domain} / {current.kind==="mc"?"4択":current.kind==="ordering"?"並べ替え":current.kind==="matching"?"組み合わせ":"ケーススタディ"} {(current.unscored||current.pilot)?" / 採点対象外":""}</p><h2>{current.prompt}</h2>
          {renderQuestion(current,currentAnswer,setCurrentAnswer)}
          {feedback?<div className={current.unscored||current.pilot?"neutral-feedback":feedbackEnabled?(feedback.correct?"good":"bad"):"neutral-feedback"}><b>{current.unscored||current.pilot?"調査問題":feedbackEnabled?(feedback.correct?"正解！":"不正解"):"回答を記録しました"}</b>{feedbackEnabled&&<><p>正解: {current.kind==="mc"?current.answer:current.kind==="ordering"?(current.structure.items||[]).join(" → "):current.kind==="matching"?(current.structure.pairs||[]).map((p:any)=>p.left+" ⇔ "+p.right).join(" / "):"ケース内の各設問を確認してください"}</p><p>{feedback.explanation||current.explanation}</p></>}<button className="primary" onClick={nextQuestion}>{quizMode==="endless"?"次の問題へ":quizIndex===quiz.length-1?"結果を見る":"次の問題へ"}</button></div>:<div className="quiz-actions"><button className="primary" disabled={!answerComplete(current,currentAnswer)} onClick={submitAnswer}>回答を確定</button>{quizMode==="endless"&&<button onClick={stopEndless}>無限連鎖を終了</button>}</div>}
        </section>}
        {page==="questions"&&<><div className="toolbar"><input placeholder="問題文・分野・解説で検索" value={search} onChange={e=>setSearch(e.target.value)}/><select value={exam} onChange={e=>{setExam(e.target.value);setDomain("すべて")}}><option value="A">AIF</option><option value="M">MLA</option><option value="all">すべて</option></select><select value={domain} onChange={e=>setDomain(e.target.value)}><option value="すべて">すべての分野</option>{domains.map(x=><option key={x}>{x}</option>)}</select><select value={sourceFilter} onChange={e=>setSourceFilter(e.target.value)}><option value="all">全出題元</option><option value="legacy">旧版オリジナル・追加問題</option><option value="integrated">旧版の統合模試</option><option value="generated">用語から生成</option><option value="manual">手動作成</option><option value="ai">AI生成・外部取込</option></select><button onClick={()=>{setDraft(emptyDraft);setEditingId(null);go("editor")}}>＋ 新規問題</button></div><p>{filtered.length}件</p>{filtered.map(q=><article className="panel qcard" key={q.id}><div className="qmeta">{q.exam} / {q.domain} / {q.source} / {q.kind}<span className={q.approved?"approved":"pending"}>{q.pilot?"統合模試・調査問題":q.integrated_pilot?"統合模試・調査候補":q.approved?"承認済み":"確認待ち"}</span></div><b>{q.prompt}</b><p>{q.kind==="mc"?q.options.map(o=>typeof o==="string"?o:o.label).join(" / "):q.kind==="ordering"?"並べ替え: "+(q.structure.items||[]).join(" → "):q.kind==="matching"?"組み合わせ: "+(q.structure.pairs||[]).length+"組": "ケース: "+(q.structure.subquestions||[]).length+"設問"}</p><details><summary>正解・解説</summary><p>正解: {correctDisplay(q)}</p><p>{q.explanation}</p></details><div className="row-actions"><button onClick={()=>editQuestion(q)}>編集</button><button onClick={()=>approve(q)}>{q.approved?"承認解除":"承認する"}</button><button className="danger" onClick={()=>removeQuestion(q)}>削除</button></div></article>)}</>}
        {page==="editor"&&<section className="panel form"><h3>{editingId?"問題を編集":"オリジナル問題を作成"}</h3><label>問題形式<select value={draft.kind} onChange={e=>setDraft({...draft,kind:e.target.value as Kind})}><option value="mc">4択・選択問題</option><option value="ordering">並べ替え</option><option value="matching">組み合わせ</option><option value="case">ケーススタディ</option></select></label><label>試験<select value={draft.exam} onChange={e=>setDraft({...draft,exam:e.target.value})}><option value="A">AIF</option><option value="M">MLA</option></select></label><label>分野<input value={draft.domain} onChange={e=>setDraft({...draft,domain:e.target.value})}/></label><label>トピック<input value={draft.topic} onChange={e=>setDraft({...draft,topic:e.target.value})}/></label><label>問題文<input value={draft.prompt} onChange={e=>setDraft({...draft,prompt:e.target.value})}/></label>
          {draft.kind==="mc"&&<><label>選択肢（1行に1つ）<textarea value={draft.options} onChange={e=>setDraft({...draft,options:e.target.value})}/></label><label>正解（選択肢と同じ文字列）<input value={draft.answer} onChange={e=>setDraft({...draft,answer:e.target.value})}/></label></>}
          {draft.kind==="ordering"&&<label>正しい順番で項目を入力（1行に1つ）<textarea value={draft.items} onChange={e=>setDraft({...draft,items:e.target.value})}/></label>}
          {draft.kind==="matching"&&<label>正しい組み合わせを1行ずつ入力（左 → 右）<textarea value={draft.pairs} onChange={e=>setDraft({...draft,pairs:e.target.value})}/></label>}
          {draft.kind==="case"&&<><label>共通シナリオ<textarea value={draft.scenario} onChange={e=>setDraft({...draft,scenario:e.target.value})}/></label><label>小問JSON（prompt/options/answer/explanationを持つ配列）<textarea rows={10} value={draft.subquestions} onChange={e=>setDraft({...draft,subquestions:e.target.value})}/></label></>}
          <label>解説<textarea value={draft.explanation} onChange={e=>setDraft({...draft,explanation:e.target.value})}/></label><label>難易度<select value={draft.difficulty} onChange={e=>setDraft({...draft,difficulty:+e.target.value})}>{[1,2,3,4,5].map(n=><option key={n} value={n}>{n}</option>)}</select></label><button className="primary" onClick={saveDraft}>下書き保存</button><button onClick={()=>{setDraft(emptyDraft);setEditingId(null);go("questions")}}>キャンセル</button></section>}
        {page==="import"&&<section className="panel form"><h3>AIで問題を生成</h3><p>バックエンドに設定したAIプロバイダーを使います。APIキーはブラウザへ渡しません。生成問題は未承認で保存されます。</p><label>学習対象<input value="AWS AIF" readOnly/></label><label>分野<input value={aiDomain} onChange={e=>setAiDomain(e.target.value)}/></label><label>問題数<input type="number" min="1" max="20" value={aiCount} onChange={e=>setAiCount(Math.max(1,Math.min(20,+e.target.value)))}/></label><div className="kind-checks"><span>生成形式:</span>{(["mc","ordering","matching","case"] as Kind[]).map(k=><label key={k}><input type="checkbox" checked={aiKinds.includes(k)} onChange={e=>setAiKinds(e.target.checked?aiKinds.concat(k):aiKinds.filter(x=>x!==k))}/>{k}</label>)}</div><label>生成指示<textarea value={aiPrompt} onChange={e=>setAiPrompt(e.target.value)}/></label><button className="primary" disabled={aiBusy||!aiKinds.length} onClick={generateAI}>{aiBusy?"生成中…":"AIで問題を生成"}</button><hr/><h3>外部AIの問題を取り込む</h3><p>ChatGPT・Claudeなどで作成したJSONを選択できます。問題は未承認で取り込まれます。</p><input type="file" accept=".json,application/json" onChange={e=>e.target.files?.[0]&&importFile(e.target.files[0])}/><button onClick={()=>{const data={questions:[{exam:"A",domain:"生成AI",kind:"mc",prompt:"問題文",options:["選択肢A","選択肢B"],answer:"選択肢A",explanation:"解説",approved:false}]};const a=document.createElement("a");const u=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));a.href=u;a.download="aws-study-question-template.json";a.click();URL.revokeObjectURL(u)}}>JSONテンプレート</button><hr/><h3>旧版の学習データ</h3><p>旧版HTMLの画面でエクスポートした aws-study-legacy-browser-data.json を取り込めます。誤答ノートと個人メモを新しいメモ機能に移し、元データもそのままアーカイブします。</p><p>移行状態: {legacy.imported?"取り込み済み":"未取り込み"}</p></section>}
        {page==="glossary"&&<section className="panel"><h3>用語検索</h3><input placeholder="用語・説明・分野を検索" value={glossaryQuery} onChange={e=>setGlossaryQuery(e.target.value)}/><p>{glossary.filter(x=>(exam==="all"||x.exam===exam)&&(!glossaryQuery||[x.term,x.definition,x.domain].join(" ").toLowerCase().includes(glossaryQuery.toLowerCase()))).length}件</p>{glossary.filter(x=>(exam==="all"||x.exam===exam)&&(!glossaryQuery||[x.term,x.definition,x.domain].join(" ").toLowerCase().includes(glossaryQuery.toLowerCase()))).map(x=><div className="gloss" key={x.id}><small>{x.exam==="A"?"AIF":"MLA"} / {x.domain}</small><b>{x.term}</b><p>{x.definition}</p></div>)}</section>}
        {page==="notes"&&<><section className="panel form"><h3>自分用メモを追加</h3><label>関連用語（任意）<input value={memoTerm} onChange={e=>setMemoTerm(e.target.value)}/></label><label>メモ<textarea value={memoText} onChange={e=>setMemoText(e.target.value)} placeholder="覚え方、間違えた理由、補足など"/></label><button className="primary" onClick={saveMemo}>メモを保存</button></section><section className="panel"><h3>間違いノート（問題）</h3>{mistakes.length?mistakes.map(q=><article className="review-row" key={q.id}><b>{q.prompt}</b><span>誤答 {q.wrong_count}回</span><p>{q.explanation}</p><button onClick={()=>beginSession("mistake-review",[q],{questionId:q.id},true)}>この問題を復習</button></article>):<p>問題演習で間違えた問題はここに蓄積されます。</p>}</section><section className="panel"><h3>個人メモ・旧版から移行したメモ</h3><button onClick={exportNotes}>メモをMarkdownで書き出す</button><input placeholder="メモを検索" value={memoQuery} onChange={e=>setMemoQuery(e.target.value)}/>{memos.filter(m=>(m.term+" "+m.body).toLowerCase().includes(memoQuery.toLowerCase())).map(m=><article className="memo-card" key={m.id}><small>{m.category} {m.term&&" / "+m.term}</small><p>{m.body}</p><div className="row-actions">{m.category!=="mistake"&&<button onClick={()=>addMemoToGlossary(m)}>用語集へ登録</button>}<button onClick={()=>editMemo(m)}>編集</button><button className="danger" onClick={()=>deleteMemo(m)}>削除</button></div></article>)}</section></>}
        {page==="history"&&<><section className="panel"><h3>新アプリの解答履歴</h3>{history.map((x,i)=><article className="review-row" key={i}><span>{x.correct?"正解":"不正解"}</span><b>{x.question?.prompt||"保存済み問題"}</b><p>回答: {JSON.stringify(x.user_answer)} / {new Date(x.answered_at).toLocaleString("ja-JP")}</p></article>)}</section>{legacyArchive.imported&&<section className="panel"><h3>旧版から移行した履歴アーカイブ</h3><p>旧版では出題回避用に保存されていた履歴です。正誤や回答時刻が含まれないため、解答履歴として再計算せず原形で保持しています。</p><p>通常の出題履歴: {Array.isArray(legacyArchive.data.aws_hist)?legacyArchive.data.aws_hist.length:0}件 / 統合模試履歴: {Array.isArray(legacyArchive.data.aws_intHist)?legacyArchive.data.aws_intHist.length:0}件</p><details><summary>旧版の履歴データを確認</summary><pre>{JSON.stringify({aws_hist:legacyArchive.data.aws_hist||[],aws_intHist:legacyArchive.data.aws_intHist||[]},null,2)}</pre></details></section>}</>}
        {page==="sessions"&&<section className="panel"><h3>受験履歴</h3>{sessions.map(s=><article className="review-row" key={s.id}><b>{s.mode} / {s.exam==="A"?"AIF":s.exam==="M"?"MLA":"全試験"}</b><p>{s.completed_at?"完了: "+new Date(s.completed_at).toLocaleString("ja-JP"):"未完了"} / {s.correct}/{s.total}問正解 / {s.mode==="integrated"?s.score+"点":s.score+"%"}</p></article>)}</section>}
      </>}
    </main>
    {toast&&<div className="toast">{toast}</div>}
  </div>;
}
