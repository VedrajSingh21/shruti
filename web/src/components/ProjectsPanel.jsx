import { useEffect, useId, useState } from "react";
import { FolderOpen, Plus, ArrowRight, FileText, Beaker, ChevronLeft, CheckCircle2 } from "lucide-react";

const panel="workspace-panel";
const action="workspace-action";
const soft="workspace-secondary";
const control="workspace-input";

async function api(path, csrf, body, signal) {
  const response=await fetch(path,{cache:"no-store",signal,...(body!==undefined?{
    method:"POST",headers:{"Content-Type":"application/json","X-Shruti-CSRF":csrf},body:JSON.stringify(body)
  }:{})});
  if(!(response.headers.get("content-type")||"").includes("application/json"))throw Error("Start the private local backend first.");
  const data=await response.json();
  if(!response.ok)throw Error(data.error||"Workspace request failed.");
  return data;
}
function Field({label,value,change,placeholder,area=false,required=false,maxLength=500,options}) {
  const id=useId();
  const common={id,value,onChange:e=>change(e.target.value),required,className:control};
  return <div><label htmlFor={id} className="workspace-label">{label}</label>{options?<select {...common}>{options.map(([v,l])=><option value={v} key={v}>{l}</option>)}</select>:area?<textarea {...common} maxLength={maxLength} placeholder={placeholder} rows={3}/>:<input {...common} maxLength={maxLength} placeholder={placeholder}/>}</div>;
}
const reps=[["manual","Custom variation"],["number_format","Number format"],["code_mix","Code mixing"],["abbreviation","Abbreviation"],["punctuation","Punctuation"],["context","Context"],["devanagari_digits","Convert ASCII digits to Devanagari"],["latin_digits","Convert Devanagari digits to ASCII"]];
const kinds=[["currency","Currency (INR)"],["date","Date (YYYY-MM-DD)"],["time","Time (HH:MM)"],["identifier","Fictional identifier"],["measurement","Measurement (kg / mg)"],["acronym","Acronym (EMI)"]];
const fresh={name:"",baseline:"",variant:"",representation:"number_format",kind:"currency",role:"",expected:"",anchors:"",unit:"",fictional:""};
function CheckBadge({result}) {
 const status=result?.status||"unresolved_evaluation";
 const map={automated_pass:["Text matches","good"],suspected_mismatch:["Potential mismatch","warn"],unresolved_evaluation:["Unresolved","neutral"],ambiguous_input:["Ambiguous input","neutral"]};
 const [label,kind]=map[status]||map.unresolved_evaluation;
 return <span className={`workspace-pill ${kind}`}>{label}</span>;
}

export default function ProjectsPanel({session}) {
 const [projects,setProjects]=useState([]),[detail,setDetail]=useState(null),[name,setName]=useState(""),[description,setDescription]=useState("");
 const [draft,setDraft]=useState(fresh),[showDraft,setShowDraft]=useState(false),[expanded,setExpanded]=useState(""),[transcript,setTranscript]=useState({base:"",variant:"",fictional:false});
 const [busy,setBusy]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const csrf=session?.csrf;
 async function load(signal){if(!csrf){setLoading(false);return;}setLoading(true);try{const d=await api("/api/projects",csrf,undefined,signal);if(!signal?.aborted)setProjects(d.projects);}catch(e){if(!signal?.aborted)setError(e.message);}finally{if(!signal?.aborted)setLoading(false);}}
 useEffect(()=>{const c=new AbortController();load(c.signal);return()=>c.abort();},[csrf]);
 async function open(id){const data=await api("/api/projects/"+id,csrf);setDetail(data);setExpanded("");}
 async function action(fn){setBusy(true);setError("");setNotice("");try{await fn();await load();}catch(e){setError(e.message);}finally{setBusy(false);}}
 async function create(e){e.preventDefault();await action(async()=>{const r=await api("/api/projects",csrf,{name,description});setName("");setDescription("");await open(r.id);setShowDraft(true);setNotice("Project created. Add your first fictional test case.");});}
 async function example(){await action(async()=>{const r=await api("/api/projects/example",csrf,{});await open(r.id);setNotice("Fictional installment example created. You can check both scripts immediately.");});}
 async function addCase(e){e.preventDefault();await action(async()=>{const r=await api("/api/projects/"+detail.project.id+"/cases",csrf,draft);const updated=await api("/api/projects/"+detail.project.id,csrf);setDetail(updated);setExpanded(r.id);setShowDraft(false);setDraft(fresh);setNotice("Draft test case saved.");});}
 async function check(c,manual=false){await action(async()=>{const payload=manual?{source:"manual_transcript",baseline_input:transcript.base,variant_input:transcript.variant,fictional:transcript.fictional?"yes":""}:{source:"script"};await api("/api/cases/"+c.id+"/checks",csrf,payload);setDetail(await api("/api/projects/"+detail.project.id,csrf));setExpanded(c.id);setNotice("Offline comparison saved. This is not a live speech result.");});}
 const field=(key)=>v=>setDraft(d=>({...d,[key]:v}));
 if(!session)return <section className={panel}><h1 className="workspace-heading">Projects</h1><p className="workspace-muted">Start the local app to access your private projects.</p></section>;
 return <>
   <div className="workspace-section-heading">
    <div>{detail&&<button type="button" onClick={()=>{setDetail(null);setNotice("");setError("");}} className="workspace-text-button"><ChevronLeft size={15}/> All projects</button>}
    <p className="workspace-kicker">Workspace / Reliability test libraries</p><h1 className="workspace-heading">{detail?detail.project.name:"Your projects"}</h1><p className="workspace-muted">{detail?detail.project.description||"Create controlled script comparisons in this private project.":"Organize your fictional test scripts and critical-value checks into reusable private project libraries."}</p></div>
   </div>
   {error&&<p className="workspace-error" role="alert">{error}</p>}{notice&&<p className="workspace-notice" role="status"><CheckCircle2 size={17}/> {notice}</p>}
   {!detail?<div className="workspace-split">
    <section className={panel}><div className="workspace-panel-title"><FolderOpen size={18}/><h2>Project library</h2></div>
     {loading?<p className="workspace-muted">Loading private projects…</p>:!projects.length?<div className="workspace-empty"><FolderOpen size={28}/><h3>No projects yet</h3><p>Create a project or open a fictional example to explore the typed checker.</p></div>:<div className="workspace-project-list">{projects.map(p=><button key={p.id} type="button" className="workspace-project-row" disabled={busy} onClick={()=>action(()=>open(p.id))}><FolderOpen size={22}/><span><b>{p.name}</b><small>{p.description||"Private test library"}</small><small>{p.cases} draft cases · {p.checks} offline checks</small></span><ArrowRight size={16}/></button>)}</div>}
    </section>
    <div className="grid gap-4">
     <form onSubmit={create} className={panel}><div className="workspace-panel-title"><Plus size={18}/><h2>New project</h2></div><div className="workspace-form-stack"><Field label="Project name" value={name} change={setName} placeholder="Payment voice agent QA" maxLength={80} required/><Field label="Description (optional)" value={description} change={setDescription} placeholder="What information must remain correct?" area maxLength={400}/><button disabled={busy} className={action}>Create project <ArrowRight size={16}/></button></div></form>
     <section className={panel}><div className="workspace-panel-title"><Beaker size={18}/><h2>Explore a fictional example</h2></div><p className="workspace-muted">Compare two ways of saying a fictional ₹100 installment. No provider called.</p><button type="button" disabled={busy} onClick={example} className={soft}>Open example <ArrowRight size={16}/></button></section>
    </div>
   </div>:<>
    <div className="flex flex-wrap gap-2 mb-4"><button type="button" className={action} onClick={()=>setShowDraft(v=>!v)}><Plus size={16}/>{showDraft?"Close case editor":"Add test case"}</button><a href={"/projects/"+detail.project.id+"/export"} download="shruti-project.json" className={soft}><FileText size={16}/> Export project</a></div>
    {showDraft&&<form className={`${panel} mb-5`} onSubmit={addCase}><div className="workspace-panel-title"><Beaker size={18}/><h2>Design a draft pair</h2></div><p className="workspace-muted">Write two equivalent fictional scripts with one critical value that should survive transcription. This creates an unreviewed draft.</p>
     <div className="workspace-form-stack"><Field label="Case name" value={draft.name} change={field("name")} required maxLength={80} placeholder="Preserve an installment"/><div className="grid gap-3 md:grid-cols-2"><Field label="Baseline script" value={draft.baseline} change={field("baseline")} placeholder="आपकी किस्त सौ रुपये है।" area required/><Field label="Variation script" value={draft.variant} change={field("variant")} placeholder="आपकी किस्त ₹100 है।" area required={!["devanagari_digits","latin_digits"].includes(draft.representation)}/></div>
       <Field label="Representation" value={draft.representation} change={field("representation")} options={reps}/><div className="grid gap-3 md:grid-cols-2"><Field label="Critical type" value={draft.kind} change={field("kind")} options={kinds}/><Field label="Critical field name" value={draft.role} change={field("role")} placeholder="installment" required maxLength={80}/></div>
       <div className="grid gap-3 md:grid-cols-2"><Field label="Expected exact value" value={draft.expected} change={field("expected")} placeholder="100" required maxLength={50}/><Field label="Measurement unit" value={draft.unit} change={field("unit")} options={[["","Not applicable"],["kg","kg"],["mg","mg"]]}/></div>
       <Field label="Role anchors (one per line)" value={draft.anchors} change={field("anchors")} area required maxLength={606} placeholder="आपकी किस्त"/><label className="workspace-check"><input type="checkbox" checked={draft.fictional==="yes"} onChange={e=>field("fictional")(e.target.checked?"yes":"")} required/> These scripts are fictional and contain no sensitive or real identifier data.</label><button className={action} disabled={busy}>Save draft test case</button></div>
    </form>}
    <section className={panel}><div className="workspace-panel-title"><FileText size={18}/><h2>Test cases · {detail.cases.length}</h2></div>
      {!detail.cases.length&&<div className="workspace-empty"><Beaker size={28}/><h3>Build your first test pair</h3><p>Use the case editor to add two equivalent scripts and a typed assertion.</p></div>}
      <div className="grid gap-3">{detail.cases.map(c=><article className="workspace-case-card" key={c.id}><div className="flex flex-wrap items-center justify-between gap-2"><div><h3>{c.name}</h3><small>{c.baseline.assertions[0].target_role} · expected {c.baseline.assertions[0].expected} {c.baseline.assertions[0].unit||""}</small></div><span className="workspace-pill neutral">Draft · {c.checks.length} checks</span></div>
       <div className="grid gap-3 my-3 md:grid-cols-2"><div className="workspace-script"><small>BASELINE</small><p lang="hi">{c.baseline.text}</p></div><div className="workspace-script"><small>VARIATION</small><p lang="hi">{c.variant.text}</p></div></div>
       <div className="flex flex-wrap gap-2"><button className={action} disabled={busy} type="button" onClick={()=>check(c)}>Check both scripts</button><button className={soft} type="button" onClick={()=>{setExpanded(old=>old===c.id?"":c.id);setTranscript({base:"",variant:"",fictional:false});}}>{expanded===c.id?"Hide details":"Compare transcripts & history"}</button></div>
       {expanded===c.id&&<div className="mt-4 grid gap-3"><h4 className="workspace-small-title">Manually supplied transcripts</h4><div className="grid gap-3 md:grid-cols-2"><Field label="Baseline transcript" value={transcript.base} change={v=>setTranscript(t=>({...t,base:v}))} area maxLength={2000}/><Field label="Variation transcript" value={transcript.variant} change={v=>setTranscript(t=>({...t,variant:v}))} area maxLength={2000}/></div><label className="workspace-check"><input type="checkbox" checked={transcript.fictional} onChange={e=>setTranscript(t=>({...t,fictional:e.target.checked}))}/> Fictional, non-sensitive transcript text only.</label><button type="button" className={soft} disabled={busy||!transcript.fictional||!transcript.base.trim()||!transcript.variant.trim()} onClick={()=>check(c,true)}>Compare transcripts</button>
       {c.checks.map(k=><div key={k.id} className="workspace-comparison-row"><span>{k.source==="script"?"Script check":"Manual transcript"}</span><span>Baseline <CheckBadge result={k.baseline_result}/></span><span>Variation <CheckBadge result={k.variant_result}/></span></div>)}</div>}
       {expanded!==c.id&&c.checks.length>0&&<div className="workspace-comparison-row"><span>Latest offline check</span><CheckBadge result={c.checks[0].baseline_result}/><CheckBadge result={c.checks[0].variant_result}/></div>}
      </article>)}</div>
    </section>
   </>}
 </>;
}
