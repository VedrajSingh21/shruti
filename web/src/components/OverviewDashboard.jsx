import { ArrowRight, ArrowUpRight, AudioWaveform, BookOpen, CheckCircle2, FileText, FlaskConical, FolderOpen, GitCompareArrows, Play, ShieldCheck, UploadCloud } from "lucide-react";
import { useEffect, useRef } from "react";
import { useWorkspaceReducedMotion } from "./useWorkspaceMotion";
import gsap from "gsap";
import { MynaSvg } from "./MynaMascot";

const TOOLS=[
 {id:"hub",number:"01",name:"Shruti Hub",icon:FolderOpen,desc:"Organize audio, validate datasets and save reusable acoustic references.",action:"Manage recordings"},
 {id:"anatomy",number:"02",name:"Voice Anatomy",icon:AudioWaveform,desc:"Explore pitch, spectrum, intensity and pause regions in a recording.",action:"Inspect audio"},
 {id:"comparison",number:"03",name:"Comparison Lab",icon:GitCompareArrows,desc:"See measured differences between two recordings or a saved profile.",action:"Compare recordings"},
 {id:"stress",number:"04",name:"Voice Stress Lab",icon:FlaskConical,desc:"Investigate repetition, candidate breaths and critical speech values.",action:"Run a benchmark"},
];

function SignalIllustration(){
 const heights=[10,18,12,30,26,44,60,38,70,93,54,30,65,80,52,24,44,66,96,72,34,26,45,28,17,10];
 return <div className="workspace-hero-art" aria-label="Illustration of a listening myna and abstract waveform">
   <svg viewBox="0 0 360 200" role="img" aria-label="Illustrative non-measured waveform" className="workspace-wave-illustration">
      <g fill="none" stroke="#b6a886" opacity=".38"><circle cx="180" cy="100" r="93"/><circle cx="180" cy="100" r="65"/><circle cx="180" cy="100" r="34"/><path d="M11 100H349 M180 10V190" strokeDasharray="4 6"/></g>
      {heights.map((h,i)=><line className="workspace-wave-bar" key={i} x1={30+i*12} x2={30+i*12} y1={100-h/2} y2={100+h/2} stroke={i%4===0?"#aa7539":"#45614c"} strokeWidth="4" strokeLinecap="round"/>)}
      <path d="M28 180H332" stroke="#b6a886" strokeDasharray="3 5"/>
   </svg>
   <div className="workspace-hero-bird"><MynaSvg animated className="workspace-hero-myna"/></div>
   <span className="workspace-art-caption">A little bird that listens carefully.</span>
 </div>;
}

export default function OverviewDashboard({state,navigate,report,session,act,selectSample,busy}){
 const hasAudio=state.samples.length>0;
 const frame=useRef(null);
 const reduced=useWorkspaceReducedMotion();
 useEffect(()=>{
   if(reduced||!frame.current)return;
   const ctx=gsap.context(()=>{
     const tl=gsap.timeline({defaults:{ease:"power3.out"}});
     tl.fromTo(".workspace-hero-copy > *",{opacity:0,y:13},{opacity:1,y:0,duration:.48,stagger:.065},0)
       .fromTo(".workspace-hero-art",{opacity:0,y:8},{opacity:1,y:0,duration:.65},.12)
       .fromTo(".workspace-wave-bar",{scaleY:.25,transformOrigin:"center center"},{scaleY:1,duration:.48,stagger:.018},.32)
       .fromTo(".workspace-metric",{opacity:0,y:10},{opacity:1,y:0,duration:.36,stagger:.07},.24)
       .fromTo(".workspace-overview-grid > section",{opacity:0,y:12},{opacity:1,y:0,duration:.44,stagger:.09},.38);
   },frame);
   return()=>ctx.revert();
 },[reduced]);

 function viewAudio(id=state.samples[0]?.id){if(id){selectSample(id);navigate("anatomy");}else navigate("hub");}
 async function demo(){const out=await act("/api/hub/demo",{confirm:true},"Artificial calibration recordings added. These are non-speech demo fixtures.");if(out){selectSample(out.sample_ids[0]);navigate("anatomy");}}
 const steps=[
   {name:"Add or record audio",detail:"Create a private dataset and upload a PCM WAV.",ready:state.samples.length>0,icon:UploadCloud,go:()=>navigate("hub"),button:"Open Hub"},
   {name:"Understand the signal",detail:"Listen, inspect acoustic measurements and annotate actual observations.",ready:state.samples.length>0,icon:AudioWaveform,go:()=>viewAudio(),button:"Inspect recording"},
   {name:"Compare and export",detail:"Choose two recordings or an acoustic reference and save a report.",ready:state.comparisons.length>0,icon:GitCompareArrows,go:()=>navigate("comparison"),button:"Open comparison"},
 ];
 return <div ref={frame} className="workspace-overview">
   <section className="workspace-hero">
     <div className="workspace-hero-copy">
       <span className="workspace-hero-badge"><ShieldCheck size={14}/> Developer workbench · local &amp; private</span>
       <h1>Listen deeper.<br/><em>Build better.</em></h1>
       <p>Understand how voice AI behaves before you ship it. Analyze recordings, compare acoustic characteristics, and test whether critical values survive speech.</p>
       <div className="workspace-hero-actions">
         <button className="workspace-action prominent" onClick={()=>hasAudio?viewAudio():navigate("hub")}>{hasAudio?"Continue analyzing":"Start with a recording"}<ArrowRight size={17}/></button>
         <button className="workspace-secondary prominent" disabled={busy} onClick={demo}><Play size={16}/>{busy?"Preparing example…":"Explore an example"}</button>
       </div>
       <span className="workspace-hero-note">No API key needed. The example uses clearly labelled, artificial non-speech test signals.</span>
     </div>
     <SignalIllustration/>
   </section>
   <section className="workspace-metrics" aria-label="Actual workspace counts">
      {[[FolderOpen,"Datasets",state.datasets.length],[AudioWaveform,"Recordings",state.samples.length],[FileText,"References",state.profiles.length],[GitCompareArrows,"Comparisons",state.comparisons.length]].map(([Icon,label,n])=><div key={label} className="workspace-metric"><div className="workspace-metric-icon"><Icon size={19}/></div><div><b>{n}</b><span>{label}</span></div></div>)}
   </section>
   <div className="workspace-overview-grid">
     <section className="workspace-panel workspace-journey"><div className="workspace-panel-title"><BookOpen size={20}/><h2>Get started</h2><span className="workspace-pill neutral">{hasAudio?"Continue your work":"First time here?"}</span></div>
       <p className="workspace-muted">Follow this simple path from an audio file to an evidence-backed comparison.</p>
       <div className="workspace-steps">{steps.map((step,i)=>{const Icon=step.icon;return <div className="workspace-step" key={step.name}><div className={`workspace-step-marker ${step.ready?"done":""}`}>{step.ready?<CheckCircle2 size={20}/>:<Icon size={20}/>}</div><div className="min-w-0"><small>STEP 0{i+1}</small><h3>{step.name}</h3><p>{step.detail}</p></div><button className="workspace-step-link" onClick={step.go}>{step.button}<ArrowRight size={15}/></button></div>})}</div>
     </section>
     <section className="workspace-panel"><div className="workspace-panel-title"><AudioWaveform size={20}/><h2>Recent recordings</h2></div>
       {hasAudio?<div className="workspace-recordings">{state.samples.slice(0,4).map(sample=><button key={sample.id} className="workspace-record-row" onClick={()=>viewAudio(sample.id)}><span className="workspace-record-symbol"><AudioWaveform size={19}/></span><span className="min-w-0"><b>{sample.name}</b><small>{sample.source} · {sample.duration_seconds?.toFixed?.(2)??"—"} s · {sample.sample_rate} Hz</small></span><ArrowUpRight size={15}/></button>)}</div>:<div className="workspace-empty"><AudioWaveform size={30}/><h3>Nothing recorded yet</h3><p>Your consenting audio stays here, with its analysis and recording metadata.</p><button type="button" className="workspace-secondary" onClick={()=>navigate("hub")}>Add audio <ArrowRight size={15}/></button></div>}
     </section>
   </div>
   <div className="workspace-section-heading"><div><p className="workspace-kicker">Tool library</p><h2 className="workspace-heading-small">What would you like to explore?</h2><p className="workspace-muted">Choose a task. All four workspaces share the same private audio and evidence.</p></div></div>
   <section className="workspace-tools">
     {TOOLS.map(t=>{const Icon=t.icon;return <button key={t.id} type="button" onClick={()=>navigate(t.id)} className="workspace-tool-card"><div className="workspace-tool-top"><span className="workspace-tool-icon"><Icon size={23}/></span><span>0{Number(t.number)}</span></div><h3>{t.name}</h3><p>{t.desc}</p><span className="workspace-tool-action">{t.action}<ArrowRight size={15}/></span></button>})}
   </section>
   <section className="workspace-panel workspace-research-card">
     <div className="workspace-panel-title"><FlaskConical size={19}/><h2>Research and evidence</h2></div>
     <div className="workspace-research-meta"><span><strong>{report?.completed_tts??"—"}</strong> actual synthesis clips</span><span><strong>{report?.screening?.N??"—"}</strong> human-resolved pairs</span><span><strong>{report?.screening?.unresolved??"—"}</strong> unresolved pairs</span></div>
     <p className="workspace-muted">For genuine Sarvam synthesis, independent listening and repeat confirmations, use the separately gated research console. No private credentials are exposed here.</p>
     <div className="flex flex-wrap gap-2"><button type="button" className="workspace-secondary" onClick={()=>navigate("studio")}>Try text reliability benchmark <ArrowRight size={15}/></button><button type="button" className="workspace-secondary" onClick={()=>navigate("runs")}>View actual evidence</button><a className="workspace-secondary" href="http://127.0.0.1:8767/" target="_blank" rel="noreferrer">Research console (if running) <ArrowUpRight size={14}/></a></div>
     <p className="workspace-small-note">Start that console separately with <code>run_shruti.bat --research</code> or <code>sh run_shruti.sh --research</code>. {session?.workspace_lock?"Local passphrase protection is active.":"Optional local passphrase protection: --lock."}</p>
   </section>
 </div>;
}
