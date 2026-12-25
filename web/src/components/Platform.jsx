import { cloneElement, useEffect, useId, useRef, useState } from "react";

const box = "min-w-0 rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-5 shadow-xs";
const input = "mt-1 w-full min-w-0 rounded-lg border border-[#986443]/30 bg-white/80 p-2.5 text-sm";
const button = "rounded-lg bg-[#292923] px-4 py-2.5 text-xs font-semibold text-[#F5F0E7] disabled:cursor-not-allowed disabled:opacity-40";
const secondary = "rounded-lg border border-[#986443]/35 px-3 py-2 text-xs font-semibold text-[#986443] disabled:opacity-40";
const tag = "rounded-full bg-[#986443]/10 px-2 py-1 text-xs font-semibold text-[#986443]";
const text = "text-sm leading-relaxed text-[#6A6052]";

const pretty = (value) => typeof value === "number" ? Number.isFinite(value) ? new Intl.NumberFormat("en", {maximumFractionDigits: 3}).format(value) : "—" : value == null ? "—" : String(value);
const titleCase = (s) => String(s || "").replaceAll("_", " ").replace(/^./, c => c.toUpperCase());

async function readJSON(path, csrf, body, signal) {
  const options = {cache: "no-store", signal};
  if (body !== undefined) Object.assign(options, {
    method:"POST", headers:{"Content-Type":"application/json", "X-Shruti-CSRF":csrf},
    body:JSON.stringify(body),
  });
  const response = await fetch(path, options);
  if (!(response.headers.get("content-type") || "").includes("application/json")) throw new Error("Start the local Shruti backend to use the workspace.");
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Workspace request failed.");
  return data;
}

function saveJSON(filename, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  const a = document.createElement("a"); a.href=url; a.download=filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function SectionTitle({eyebrow, title, children}) {
  return <div className="mb-7">
    <p className="text-[11px] font-semibold uppercase tracking-[.18em] text-[#986443]">{eyebrow}</p>
    <h1 className="mt-2 font-serif text-3xl leading-tight md:text-4xl">{title}</h1>
    <p className={`mt-2 max-w-3xl ${text}`}>{children}</p>
  </div>;
}

function Field({label, children}) {
  const id = useId();
  return <div className="block min-w-0 text-xs font-semibold text-[#6A6052]"><label htmlFor={id}>{label}</label>{cloneElement(children,{id})}</div>;
}

function Notice({error, message, busy}) {
  return <div role="status" aria-live="polite">{busy && <p className="mb-3 rounded-lg bg-[#E4B343]/15 p-3 text-sm">Working locally…</p>}
    {error && <p className="mb-3 rounded-lg border border-[#986443]/40 bg-[#F9E3DA] p-3 text-sm text-[#682918]">{error}</p>}
    {message && <p className="mb-3 rounded-lg bg-[#E6EFE0] p-3 text-sm text-[#263C1E]">{message}</p>}</div>;
}

function wavFromBuffer(buffer) {
  if (buffer.duration > 60.2) throw new Error("Recordings must be at most 60 seconds.");
  const channels = Math.min(buffer.numberOfChannels, 2);
  if (buffer.sampleRate < 8000 || buffer.sampleRate > 48000) throw new Error("Recordings must use 8–48 kHz.");
  const n = buffer.length, width = channels * 2, bytes = n * width;
  if (bytes + 44 > 16 * 1024 * 1024) throw new Error("Recording exceeds 16 MiB.");
  const out = new ArrayBuffer(44 + bytes), v = new DataView(out);
  const str = (off,s) => [...s].forEach((c,i)=>v.setUint8(off+i,c.charCodeAt(0)));
  str(0,"RIFF"); v.setUint32(4,36+bytes,true); str(8,"WAVE"); str(12,"fmt "); v.setUint32(16,16,true);
  v.setUint16(20,1,true); v.setUint16(22,channels,true); v.setUint32(24,buffer.sampleRate,true);
  v.setUint32(28,buffer.sampleRate*width,true); v.setUint16(32,width,true); v.setUint16(34,16,true);
  str(36,"data"); v.setUint32(40,bytes,true);
  const data = Array.from({length:channels},(_,i)=>buffer.getChannelData(i));
  for(let i=0;i<n;i++) for(let c=0;c<channels;c++) {
    const x = Math.max(-1, Math.min(1,data[c][i]));
    v.setInt16(44+i*width+c*2,Math.round(x*(x<0?32768:32767)),true);
  }
  return new File([out],"local-recording.wav",{type:"audio/wav"});
}

function Microphone({onFile, disabled, reportError}) {
  const recorder = useRef(null), stream = useRef(null), timer = useRef(null), mounted = useRef(true);
  const [active,setActive]=useState(false), [starting,setStarting]=useState(false);
  useEffect(() => { mounted.current=true; return () => {
    mounted.current=false;
    clearTimeout(timer.current);
    if(recorder.current?.state==="recording") recorder.current.stop();
    stream.current?.getTracks().forEach(t=>t.stop());
  };},[]);
  async function start() {
    setStarting(true);
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error("Microphone recording is unavailable; upload a PCM WAV instead.");
      const s = await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:false});
      if (!mounted.current) {s.getTracks().forEach(t=>t.stop());return;}
      stream.current=s;
      const chunks=[];
      const r = new MediaRecorder(s);
      recorder.current=r;
      r.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
      r.onstop=async()=>{
        clearTimeout(timer.current); s.getTracks().forEach(t=>t.stop());
        if(!mounted.current)return;
        setActive(false);
        let context;
        try {
          const blob = new Blob(chunks,{type:r.mimeType});
          const Context=window.AudioContext || window.webkitAudioContext;
          context=new Context({sampleRate:16000});
          const decoded=await context.decodeAudioData(await blob.arrayBuffer());
          if(mounted.current)onFile(wavFromBuffer(decoded));
        }catch(e){if(mounted.current)reportError(e.message || "Could not decode the recording.");}
        finally{if(context)await context.close();}
      };
      r.start(); setActive(true);
      timer.current=setTimeout(()=>{if(r.state==="recording")r.stop();},59000);
    }catch(e){reportError(e.message || "Microphone access was not granted.");stream.current?.getTracks().forEach(t=>t.stop());}
    finally{if(mounted.current)setStarting(false);}
  }
  return active ? <button type="button" onClick={()=>recorder.current?.stop()} className={secondary}>Stop recording</button> :
    <button type="button" disabled={disabled||starting} onClick={start} className={secondary}>{starting?"Waiting for permission…":"Record locally (max 60s)"}</button>;
}

async function encodeFile(file) {
  if (!file || file.size > 16*1024*1024) throw new Error("Choose a PCM WAV of at most 16 MiB.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  let encoded="";
  for(let i=0;i<bytes.length;i+=32768) encoded+=String.fromCharCode(...bytes.subarray(i,i+32768));
  return btoa(encoded);
}

function Overview({state, navigate, report, session}) {
  const tiles = [
    ["anatomy","01 · Voice Anatomy","Inspect the acoustic structure of your recordings.","Waveform · spectrogram · pauses · pitch"],
    ["hub","02 · Shruti Hub","Curate private datasets and acoustic reference profiles.","Validated audio · source provenance"],
    ["stress","03 · Voice Stress Lab","Investigate repeated audio behavior and Hindi reliability.","Acoustic distributions · controlled benchmarks"],
    ["comparison","04 · Comparison Lab","Compare measured human and synthetic speech properties.","Saved comparisons · raw metrics"],
  ];
  return <>
    <SectionTitle eyebrow="Shruti · voice AI engineering" title="Listen deeper. Build better.">A developer workbench for understanding—not simply generating—speech. Everything here is driven by locally recorded or supplied evidence.</SectionTitle>
    <div className="mb-8 grid grid-cols-2 gap-3 md:grid-cols-4">
      {[["Private datasets",state.datasets.length],["Audio samples",state.samples.length],["Acoustic profiles",state.profiles.length],["Comparisons",state.comparisons.length]].map(([l,n])=><div key={l} className={box}><span className="block font-serif text-3xl">{n}</span><span className={text}>{l}</span></div>)}
    </div>
    <div className="grid gap-4 md:grid-cols-2">{tiles.map(([id,name,desc,meta])=><button key={id} type="button" className={`${box} text-left hover:border-[#986443]/70`} onClick={()=>navigate(id)}>
      <h2 className="font-serif text-xl">{name}</h2><p className={`mt-2 ${text}`}>{desc}</p><small className="mt-4 block font-semibold text-[#986443]">{meta} →</small>
    </button>)}</div>
    <div className={`${box} mt-6`}><h2 className="font-serif text-xl">Research &amp; privacy</h2>
      <p className={`mt-2 ${text}`}>Completed TTS clips: {report?.completed_tts ?? "—"} · Human-resolved pairs: {report?.screening?.N ?? "—"}. Synthetic fixtures and offline measurements are not verified speech findings.</p>
      <p className={text}>Live provider experiments stay in the gated research console. In a second terminal run <code>run_shruti.bat --research</code> (Windows) or <code>sh run_shruti.sh --research</code>, then <a className="font-semibold text-[#986443] underline" href="http://127.0.0.1:8767/" target="_blank" rel="noreferrer">open the local research lab</a>. Import actual saved run audio into Hub when authorized.</p>
      <p className={text}>{session?.workspace_lock ? "Local passphrase protection active." : "Single-user loopback workspace. Use --lock for optional passphrase protection on a shared machine."} Recordings and profiles stay local.</p>
    </div>
  </>;
}

function Hub({state, act, navigate, selectSample, runs, busy, reportError, csrf}) {
  const [datasetName,setDatasetName]=useState(""), [description,setDescription]=useState(""), [language,setLanguage]=useState("hi-IN"), [license,setLicense]=useState("Private / not licensed for redistribution");
  const [dataset,setDataset]=useState(""), [sampleName,setSampleName]=useState(""), [source,setSource]=useState("unknown"), [transcript,setTranscript]=useState(""), [rights,setRights]=useState(false), [file,setFile]=useState(null), [run,setRun]=useState("");
  const [profileName,setProfileName]=useState(""), [profileSamples,setProfileSamples]=useState([]);
  const [validation,setValidation]=useState(null), [validating,setValidating]=useState(false), [uploading,setUploading]=useState(false);
  const did = state.datasets.some(d=>d.id===dataset) ? dataset : state.datasets[0]?.id || "";
  const samples = state.samples.filter(s=>s.dataset_id===did);
  function chooseFile(f){setFile(f);setRun("");if(!sampleName)setSampleName(f.name.replace(/\.wav$/i,""));}
  async function submitDataset(e){e.preventDefault();const d=await act("/api/hub/datasets",{name:datasetName,description,language,license_note:license},"Dataset saved.");if(d){setDataset(d.id);setDatasetName("");setDescription("");}}
  async function submitSample(e){
    e.preventDefault();
    if(!did||!rights||!sampleName.trim()||(!file&&!run)||uploading)return;
    setUploading(true);
    const body={dataset_id:did,name:sampleName,source,transcript,rights_confirmed:rights};
    let s;
    try{
      if(run)s=await act("/api/hub/import-run",{...body,run_id:run},"Research audio imported privately.");
      else s=await act("/api/hub/upload",{...body,wav_base64:await encodeFile(file)},"WAV validated, analyzed and saved.");
    }catch(error){reportError(error.message);return;}finally{setUploading(false);}
    if(s){setSampleName("");setFile(null);setRun("");setTranscript("");setRights(false);selectSample(s.id);navigate("anatomy");}
  }
  async function validateDataset(){
    setValidating(true);setValidation(null);
    try{setValidation(await readJSON("/api/hub/dataset/"+did+"/validate",csrf));}
    catch(error){reportError(error.message);}
    finally{setValidating(false);}
  }
  async function createProfile(e){e.preventDefault();const p=await act("/api/hub/profiles",{name:profileName,sample_ids:profileSamples},"Acoustic reference profile saved.");if(p){setProfileName("");setProfileSamples([]);}}
  return <>
    <SectionTitle eyebrow="Pillar 02 · Shruti Hub" title="Build your private speech library.">Create datasets, upload consenting recordings, validate their technical format and save reusable acoustic measurements. Nothing here clones a voice or publishes a recording.</SectionTitle>
    <div className="grid gap-4 lg:grid-cols-2">
      <form className={box} onSubmit={submitDataset}><h2 className="font-serif text-xl">Create dataset</h2>
        <div className="mt-4 space-y-3">
          <Field label="Dataset name"><input required value={datasetName} maxLength={80} onChange={e=>setDatasetName(e.target.value)} className={input}/></Field>
          <Field label="Description"><textarea value={description} maxLength={400} onChange={e=>setDescription(e.target.value)} className={input}/></Field>
          <Field label="Language"><input value={language} maxLength={32} onChange={e=>setLanguage(e.target.value)} className={input}/></Field>
          <Field label="Rights / license note"><input value={license} maxLength={250} onChange={e=>setLicense(e.target.value)} className={input}/></Field>
          <button disabled={busy} className={button}>Create dataset</button>
        </div></form>
      <form className={box} onSubmit={submitSample}><h2 className="font-serif text-xl">Add audio sample</h2>
        <div className="mt-4 space-y-3">
          <Field label="Dataset"><select className={input} value={did} onChange={e=>setDataset(e.target.value)} required>{!state.datasets.length&&<option value="">Create a dataset first</option>}{state.datasets.map(d=><option value={d.id} key={d.id}>{d.name}</option>)}</select></Field>
          <Field label="Sample label"><input required value={sampleName} maxLength={80} onChange={e=>setSampleName(e.target.value)} className={input}/></Field>
          <Field label="Source"><select value={run?"synthetic":source} disabled={!!run} onChange={e=>setSource(e.target.value)} className={input}><option value="unknown">Unknown / test fixture</option><option value="human">Consenting human</option><option value="synthetic">Synthetic / AI</option></select></Field>
          <Field label="Private PCM WAV (8–48 kHz, mono/stereo, ≤60s, ≤16 MiB)"><input type="file" accept=".wav,audio/wav,audio/x-wav" disabled={busy} onChange={e=>{if(e.target.files[0])chooseFile(e.target.files[0]);}} className={input}/></Field>
          <Microphone onFile={chooseFile} disabled={busy} reportError={reportError}/>
          {file&&<p className="text-xs text-[#6A6052]">Selected: {file.name}, {(file.size/1024).toFixed(1)} KiB</p>}
          <Field label="Or import a saved research WAV"><select value={run} onChange={e=>{setRun(e.target.value);if(e.target.value){setFile(null);setSampleName("Research run "+e.target.value.slice(0,10));}}} className={input}><option value="">No saved research run selected</option>{runs.filter(r=>r.audio_url).map(r=><option key={r.run_id} value={r.run_id}>{r.case_id} · {r.representation} · {r.run_id.slice(0,8)}</option>)}</select></Field>
          <Field label="Optional private transcript"><textarea value={transcript} maxLength={2000} onChange={e=>setTranscript(e.target.value)} className={input}/></Field>
          <label className="flex items-start gap-2 text-xs leading-relaxed text-[#6A6052]"><input type="checkbox" checked={rights} onChange={e=>setRights(e.target.checked)} required/>I have the right and consent to store and analyze this recording privately. No public sharing or training is authorized.</label>
          <button className={button} disabled={!did||!rights||!sampleName.trim()||(!file&&!run)||busy||uploading}>{uploading?"Preparing audio…":"Validate, analyze & save audio"}</button>
        </div></form>
    </div>
    <section className={`${box} mt-5`}><h2 className="font-serif text-xl">Datasets · {state.datasets.length}</h2>
      <p className={text}>Technical checks validate WAV format and bounded size. Content and consent require human verification.</p>
      <div className="mt-3 flex flex-wrap gap-2">{state.datasets.map(d=><button key={d.id} type="button" className={did===d.id?button:secondary} onClick={()=>setDataset(d.id)}>{d.name} ({d.sample_count})</button>)}</div>
      {did&&<><div className="mt-4 flex flex-wrap justify-between gap-2"><p className="text-xs text-[#6A6052]">{samples.length} samples · {pretty(samples.reduce((n,s)=>n+(s.duration_seconds||0),0))} seconds · private</p><button type="button" disabled={validating} className={secondary} onClick={validateDataset}>{validating?"Validating…":"Validate dataset"}</button><button type="button" disabled={busy||samples.length>0} className={secondary} onClick={()=>window.confirm("Delete this empty dataset?")&&act("/api/hub/delete-dataset",{id:did,confirm:true},"Empty dataset deleted.")}>Delete empty dataset</button></div>
        {validation?.dataset_id===did&&<div className="mt-3 rounded-lg bg-[#F5F0E7] p-3 text-xs"><strong>{validation.valid?"Technical integrity passed":"Technical review required"}</strong><p>{validation.validated_samples}/{validation.sample_count} valid samples · {validation.missing_transcripts} missing transcripts · {validation.duplicate_sha256_groups} duplicate groups</p><ul className="mt-2 list-disc pl-4">{validation.warnings.map((w,i)=><li key={i}>{w}</li>)}</ul><button type="button" className={secondary+" mt-2"} onClick={()=>saveJSON("shruti-dataset-validation.json",validation)}>Export validation JSON</button></div>}
        <div className="mt-3 divide-y divide-[#986443]/15">{samples.length===0&&<p className={text}>No audio uploaded yet.</p>}{samples.map(s=><div key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div className="min-w-0"><strong className="break-words text-sm">{s.name}</strong><p className="text-xs text-[#6A6052]">{s.source} · {pretty(s.duration_seconds)} s · {s.sample_rate} Hz · validated WAV</p></div><div className="flex flex-wrap gap-2"><button type="button" className={secondary} onClick={()=>{selectSample(s.id);navigate("anatomy");}}>Inspect</button><button type="button" className={secondary} disabled={busy} onClick={()=>window.confirm("Permanently remove this local audio sample and its annotations?")&&act("/api/hub/delete-sample",{id:s.id,confirm:true},"Sample deleted.")}>Delete</button></div></div>)}</div></>}
    </section>
    <div className="mt-5 grid gap-4 lg:grid-cols-2">
      <form className={box} onSubmit={createProfile}><h2 className="font-serif text-xl">Create acoustic reference</h2><p className={text}>A profile aggregates measured properties across recordings. It cannot reproduce or imitate someone’s voice.</p>
        <Field label="Profile name"><input value={profileName} onChange={e=>setProfileName(e.target.value)} required maxLength={80} className={input}/></Field>
        <div className="my-3 max-h-52 space-y-2 overflow-auto">{state.samples.map(s=><label key={s.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={profileSamples.includes(s.id)} onChange={e=>setProfileSamples(old=>e.target.checked?[...old,s.id]:old.filter(id=>id!==s.id))}/>{s.name} ({s.source})</label>)}</div>
        <button className={button} disabled={busy||!profileName.trim()||!profileSamples.length}>Save reference profile</button>
      </form>
      <section className={box}><h2 className="font-serif text-xl">Saved profiles · {state.profiles.length}</h2><div className="mt-3 space-y-3">{state.profiles.length===0&&<p className={text}>No profiles yet.</p>}{state.profiles.map(p=><details key={p.id} className="rounded-lg border border-[#986443]/20 p-3"><summary className="cursor-pointer text-sm font-semibold">{p.name} · {p.sources.length} samples</summary><div className="mt-3 text-xs text-[#6A6052]">{Object.entries(p.metrics).slice(0,12).map(([k,v])=><p key={k}>{titleCase(k)}: {pretty(v.mean)} ({v.count} measured)</p>)}</div><div className="mt-3 flex flex-wrap gap-2"><button type="button" className={secondary} onClick={()=>saveJSON("shruti-acoustic-profile.json",p)}>Export JSON</button><button type="button" className={secondary} disabled={busy} onClick={()=>window.confirm("Delete this acoustic reference profile?")&&act("/api/hub/delete-profile",{id:p.id,confirm:true},"Profile deleted.")}>Delete</button></div></details>)}</div></section>
    </div>
  </>;
}

function Waveform({analysis,seek}) {
  const duration=analysis.duration_seconds||1;
  return <svg role="img" aria-label="Measured waveform with pause and unverified candidate regions" viewBox="0 0 740 160" className="w-full rounded-lg bg-[#F5F0E7]">
    <line x1="0" x2="740" y1="80" y2="80" stroke="#986443" opacity=".3"/>
    {analysis.pauses?.map((r,i)=><rect key={i} x={740*r.start/duration} width={Math.max(1,740*(r.end-r.start)/duration)} y="3" height="154" fill="#986443" opacity=".13"/>)}
    {analysis.breath_candidates?.map((r,i)=><rect key={i} x={740*r.start/duration} width={Math.max(1,740*(r.end-r.start)/duration)} height="154" y="3" fill="#E4B343" opacity=".27"/>)}
    {analysis.waveform?.map((v,i)=><line key={i} x1={740*v.time/duration} x2={740*v.time/duration} y1={80-72*v.max} y2={80-72*v.min} stroke="#244c38" strokeWidth="1.4"/>)}
    <rect x="0" y="0" width="740" height="160" fill="transparent" onClick={e=>{const b=e.currentTarget.getBoundingClientRect();seek((e.clientX-b.left)/b.width*duration);}}/>
  </svg>;
}

function Contour({points,field,duration,min,max,label}) {
  const good=points?.filter(v=>typeof v[field]==="number")||[];
  if(!good.length)return <div className="rounded-lg bg-[#F5F0E7] p-4 text-xs text-[#6A6052]">No reliable {label.toLowerCase()} estimates.</div>;
  const range=(max-min)||1;
  return <svg role="img" aria-label={label} viewBox="0 0 740 110" className="w-full rounded-lg bg-[#F5F0E7]"><line x1="0" y1="105" x2="740" y2="105" stroke="#986443" opacity=".2"/>
    {good.map((v,i)=><circle key={i} cx={740*v.time/Math.max(duration,.001)} cy={5+100*(1-Math.max(0,Math.min(1,(v[field]-min)/range)))} r="1.6" fill="#986443"/>)}</svg>;
}

function Spectrogram({spec}) {
  const canvas=useRef(null);
  useEffect(()=>{
    const el=canvas.current, ctx=el?.getContext("2d"), rows=spec?.values_db;
    if(!ctx||!rows?.length||!rows[0]?.length)return;
    ctx.clearRect(0,0,el.width,el.height);
    const bw=el.width/rows.length,bh=el.height/rows[0].length;
    rows.forEach((r,x)=>r.forEach((db,y)=>{
      const value=Math.max(0,Math.min(1,(db+90)/90));
      ctx.fillStyle=`rgb(${Math.round(245-120*value)},${Math.round(240-170*value)},${Math.round(231-190*value)})`;
      ctx.fillRect(x*bw,el.height-(y+1)*bh,bw+.5,bh+.5);
    }));
  },[spec]);
  return spec?.values_db?.length?<canvas ref={canvas} width={740} height={180} role="img" aria-label="Relative spectral-energy spectrogram" className="h-auto w-full rounded-lg bg-[#F5F0E7]"/>:<p className={text}>No spectrogram available.</p>;
}

function Anatomy({state, csrf, sampleId, selectSample, act, busy}) {
  const id=state.samples.some(s=>s.id===sampleId)?sampleId:state.samples[0]?.id||"";
  const [detail,setDetail]=useState(null), [error,setError]=useState(""), [loading,setLoading]=useState(false);
  const [start,setStart]=useState(""),[end,setEnd]=useState(""),[label,setLabel]=useState("unresolved"),[reviewer,setReviewer]=useState(""),[notes,setNotes]=useState(""),[attest,setAttest]=useState(false);
  const player=useRef(null), regionEnd=useRef(null);
  async function refresh(signal){if(!id){setDetail(null);return;}setLoading(true);try{const d=await readJSON("/api/hub/sample/"+id,csrf,undefined,signal);if(!signal?.aborted){setDetail(d);setError("");}}catch(e){if(!signal?.aborted){setDetail(null);setError(e.message);}}finally{if(!signal?.aborted)setLoading(false);}}
  useEffect(()=>{const c=new AbortController();setDetail(null);setStart("");setEnd("");setAttest(false);refresh(c.signal);return()=>c.abort();},[id,csrf]);
  function seek(t,end=null){if(player.current&&Number.isFinite(t)){regionEnd.current=end;player.current.currentTime=Math.min(t,player.current.duration||t);player.current.play().catch(()=>{});}}
  function onTimeUpdate(){if(regionEnd.current!=null&&player.current?.currentTime>=regionEnd.current){player.current.pause();regionEnd.current=null;}}
  async function annotate(e){e.preventDefault();if(!attest)return;const a=await act("/api/hub/annotations",{sample_id:id,start_seconds:Number(start),end_seconds:Number(end),label,reviewer,notes,attested:true},"Manual annotation recorded.");if(a){setAttest(false);setNotes("");await refresh();}}
  const a=detail?.analysis;
  return <>
    <SectionTitle eyebrow="Pillar 01 · Voice Anatomy" title="Inspect what you hear.">Measure time, amplitude, spectrum, pitch estimates and silence directly. Candidate breath regions are heuristic observations, not proven inhalations. Verify them by listening.</SectionTitle>
    <section className={box}><Field label="Audio recording"><select value={id} onChange={e=>selectSample(e.target.value)} className={input}>{!state.samples.length&&<option value="">Upload audio in Shruti Hub first</option>}{state.samples.map(s=><option key={s.id} value={s.id}>{s.name} · {s.source}</option>)}</select></Field></section>
    {loading&&<p className="mt-4 text-sm">Loading measured audio…</p>}
    {error&&<p role="alert" className="mt-4 text-sm text-[#986443]">{error}</p>}
    {a&&<>
      <section className={`${box} mt-5`}><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-serif text-xl">{detail.name}</h2><p className={text}>{pretty(a.duration_seconds)} seconds · {a.sample_rate} Hz · {a.channels} channel(s) · {a.version} · {detail.source}</p></div><span className={tag}>Private measured audio</span></div>
        <audio ref={player} onTimeUpdate={onTimeUpdate} src={"/api/hub/audio/"+id} className="mt-3 w-full" controls preload="metadata"/>
        <div className="mt-4"><h3 className="mb-2 text-sm font-semibold">Waveform / region timeline</h3><Waveform analysis={a} seek={seek}/><p className="text-xs text-[#6A6052]">Brown: detected pause · gold: unverified candidate breath · click timeline to listen.</p></div>
        <div className="mt-5"><h3 className="mb-2 text-sm font-semibold">Spectrogram</h3><Spectrogram spec={a.spectrogram}/><p className="text-xs text-[#6A6052]">Time → · low to high frequency ↑ · relative spectral energy</p></div>
        <div className="mt-5"><h3 className="mb-2 text-sm font-semibold">Pitch estimate (Hz)</h3><Contour points={a.pitch} field="hz" duration={a.duration_seconds} min={50} max={500} label="Pitch estimates"/></div>
        <div className="mt-5"><h3 className="mb-2 text-sm font-semibold">Relative intensity (dBFS)</h3><Contour points={a.energy} field="dbfs" duration={a.duration_seconds} min={-90} max={0} label="Relative audio intensity"/></div>
      </section>
      <section className={`${box} mt-5`}><h2 className="font-serif text-xl">Measured characteristics</h2><div className="mt-3 grid grid-cols-2 gap-3 lg:grid-cols-4">{Object.entries(a.metrics).map(([k,v])=><div key={k} className="rounded-lg border border-[#986443]/15 bg-[#F5F0E7] p-3"><p className="font-serif text-xl">{pretty(v)}</p><p className="break-words text-xs text-[#6A6052]">{titleCase(k)}</p></div>)}</div>
        <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-[#6A6052]">{a.warnings?.map((w,i)=><li key={i}>{w}</li>)}</ul>
        <div className="mt-3 flex flex-wrap gap-2"><button className={secondary} type="button" onClick={()=>saveJSON("shruti-voice-anatomy.json",detail)}>Export JSON</button><a className={secondary} href={"/api/hub/sample/"+id+"/report.csv"} download="shruti-voice-anatomy.csv">Export CSV</a></div>
      </section>
      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <section className={box}><h2 className="font-serif text-xl">Candidate breath regions</h2><p className={text}>Listen to a candidate before marking an actual observation.</p><div className="mt-3 max-h-56 overflow-auto">{!a.breath_candidates?.length&&<p className={text}>The heuristic did not identify candidates. That does not prove there were no breaths.</p>}{a.breath_candidates?.map((c,i)=><button key={i} type="button" className="block w-full border-b border-[#986443]/15 py-2 text-left text-xs hover:underline" onClick={()=>{setStart(String(c.start));setEnd(String(c.end));setLabel("unresolved");setAttest(false);seek(c.start,c.end);}}>Candidate {i+1}: {pretty(c.start)}–{pretty(c.end)} s · unverified → Listen</button>)}</div>
          <h3 className="mt-4 text-sm font-semibold">Detected pauses</h3><div className="max-h-40 overflow-auto">{a.pauses?.map((c,i)=><button key={i} className="block w-full py-1 text-left text-xs" onClick={()=>seek(c.start,c.end)} type="button">{pretty(c.start)}–{pretty(c.end)} seconds · listen</button>)}</div></section>
        <form onSubmit={annotate} className={box}><h2 className="font-serif text-xl">Record independent listening</h2><div className="mt-3 grid grid-cols-2 gap-2"><Field label="Start (seconds)"><input className={input} type="number" step="0.001" min="0" max={a.duration_seconds} value={start} onChange={e=>setStart(e.target.value)} required/></Field><Field label="End (seconds)"><input className={input} type="number" step="0.001" min="0" max={a.duration_seconds} value={end} onChange={e=>setEnd(e.target.value)} required/></Field></div><Field label="Human observation"><select className={input} value={label} onChange={e=>setLabel(e.target.value)}><option value="unresolved">Unresolved</option><option value="verified">Verified audible breath</option><option value="rejected">Rejected as breath</option></select></Field><Field label="Reviewer alias"><input className={input} value={reviewer} onChange={e=>setReviewer(e.target.value)} maxLength={80} required/></Field><Field label="Listening notes"><textarea className={input} value={notes} onChange={e=>setNotes(e.target.value)} maxLength={500}/></Field>
          <label className="my-3 flex items-start gap-2 text-xs text-[#6A6052]"><input required type="checkbox" checked={attest} onChange={e=>setAttest(e.target.checked)}/>I actually listened to this interval and am recording the human observation accurately.</label><button className={button} disabled={busy||!attest||!start||!end||!reviewer.trim()}>Save annotation</button>
        </form>
      </div>
      <section className={`${box} mt-5`}><h2 className="font-serif text-xl">Saved manual observations</h2>{detail.annotations.length===0&&<p className={text}>No observations. Do not treat candidate detection as verified breathing.</p>}{detail.annotations.map(r=><div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#986443]/15 py-3 text-sm" key={r.id}><div><strong>{r.label}</strong> · {pretty(r.start_seconds)}–{pretty(r.end_seconds)}s · {r.reviewer}<p className="text-xs">{r.notes}</p></div><button type="button" className={secondary} onClick={async()=>{if(window.confirm("Delete this annotation?")){await act("/api/hub/delete-annotation",{id:r.id,confirm:true},"Annotation deleted.");await refresh();}}}>Delete</button></div>)}</section>
    </>}
  </>;
}

function Compare({state, act, csrf, busy}) {
  const [name,setName]=useState(""), [left,setLeft]=useState(""), [right,setRight]=useState(""), [result,setResult]=useState(null), [error,setError]=useState("");
  const opts=[...state.samples.map(s=>({value:"sample:"+s.id,label:s.name+" · "+s.source})),...state.profiles.map(p=>({value:"profile:"+p.id,label:p.name+" · acoustic aggregate"}))];
  const l=opts.some(o=>o.value===left)?left:opts[0]?.value||"", r=opts.some(o=>o.value===right)?right:opts.find(o=>o.value!==l)?.value||"";
  async function compare(e){e.preventDefault();const [lt,li]=l.split(":"),[rt,ri]=r.split(":");const c=await act("/api/hub/compare",{name,left_type:lt,left_id:li,right_type:rt,right_id:ri},"Comparison saved.");if(c)setResult(c);}
  async function open(id){try{setResult(await readJSON("/api/hub/comparison/"+id,csrf));setError("");}catch(e){setError(e.message);}}
  const report=result?.report;
  const arm=(kind,id)=>kind==="sample"&&id?<audio controls preload="metadata" className="w-full" src={"/api/hub/audio/"+id}/>:<p className={text}>Acoustic reference profile has no generated audio.</p>;
  return <>
    <SectionTitle eyebrow="Pillar 04 · Comparison Lab" title="Compare recordings, not impressions.">Choose two recordings or an acoustic reference and a recording. All deltas describe measured properties only; they are not naturalness or identity scores.</SectionTitle>
    <form className={box} onSubmit={compare}>
      <Field label="Experiment name"><input className={input} required value={name} onChange={e=>setName(e.target.value)} maxLength={80}/></Field>
      <div className="mt-4 grid gap-4 md:grid-cols-2"><Field label="Reference"><select className={input} value={l} onChange={e=>setLeft(e.target.value)}>{!opts.length&&<option value="">Add recordings in Hub</option>}{opts.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select></Field><Field label="Candidate"><select className={input} value={r} onChange={e=>setRight(e.target.value)}>{opts.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select></Field></div>
      <button className={`${button} mt-4`} disabled={busy||!name.trim()||!l||!r||l===r}>Compare &amp; save experiment</button>
    </form>
    <section className={`${box} mt-5`}><h2 className="font-serif text-xl">Experiment history · {state.comparisons.length}</h2><div className="mt-3 flex flex-wrap gap-2">{state.comparisons.map(c=><button key={c.id} className={secondary} type="button" onClick={()=>open(c.id)}>{c.name}</button>)}</div></section>
    {error&&<p role="alert" className="mt-4 text-sm">{error}</p>}
    {report&&<section className={`${box} mt-5`}><h2 className="font-serif text-xl">{result.name}</h2><div className="mt-3 grid gap-3 md:grid-cols-2"><div><h3 className="text-sm font-semibold">{report.left.label}</h3>{arm(result.left_type,result.left_id)}</div><div><h3 className="text-sm font-semibold">{report.right.label}</h3>{arm(result.right_type,result.right_id)}</div></div>
      <div className="mt-5 overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr className="border-b border-[#986443]/25"><th className="p-2">Measured metric</th><th className="p-2">Reference</th><th className="p-2">Candidate</th><th className="p-2">Δ candidate−reference</th></tr></thead><tbody>{report.metrics.map(m=><tr key={m.key} className="border-b border-[#986443]/15"><th className="p-2 font-medium">{m.label} {m.unit?("("+m.unit+")"):""}</th><td className="p-2">{pretty(m.left)}</td><td className="p-2">{pretty(m.right)}</td><td className="p-2">{pretty(m.delta)}</td></tr>)}</tbody></table></div>
      {report.events&&<details className="mt-4 rounded-lg bg-[#F5F0E7] p-3 text-xs"><summary className="cursor-pointer font-semibold">Pause and breath observations</summary><div className="mt-3 grid gap-3 md:grid-cols-2">{Object.entries(report.events).map(([key,value])=><div key={key}><strong>{titleCase(key)}</strong><pre className="whitespace-pre-wrap break-words">{JSON.stringify(value,null,2)}</pre></div>)}</div></details>}
      <ul className="mt-4 list-disc pl-5 text-xs text-[#6A6052]">{report.limitations?.map((v,i)=><li key={i}>{v}</li>)}</ul>
      <div className="mt-4 flex flex-wrap gap-2"><button type="button" className={secondary} onClick={()=>saveJSON("shruti-comparison.json",result)}>Export JSON</button><a className={secondary} href={"/api/hub/comparison/"+result.id+"/report.csv"} download="shruti-comparison.csv">Export CSV</a><button type="button" disabled={busy} className={secondary} onClick={async()=>{if(window.confirm("Delete this saved comparison?")){const x=await act("/api/hub/delete-comparison",{id:result.id,confirm:true},"Comparison deleted.");if(x)setResult(null);}}}>Delete comparison</button></div>
    </section>}
  </>;
}

function Stress({state, act, navigate, busy}) {
  const [name,setName]=useState("Repeated recording series"),[ids,setIds]=useState([]),[matched,setMatched]=useState(false),[result,setResult]=useState(null);
  async function run(e){e.preventDefault();const out=await act("/api/hub/stress",{name,sample_ids:ids,context:{text_matched:matched?true:null}},"Repeat-series report calculated.");if(out)setResult(out);}
  const report=result?.report;
  function saveCSV(){const url=URL.createObjectURL(new Blob([result.csv],{type:"text/csv"}));const a=document.createElement("a");a.href=url;a.download="shruti-stress-series.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  return <>
    <SectionTitle eyebrow="Pillar 03 · Voice Stress Lab" title="Test consistency across repeated recordings.">Measure variability of pitch, pauses and heuristic breath candidate durations by source. Use independently verified observations to investigate breathing, and keep unmatched conditions visible.</SectionTitle>
    <div className="grid gap-4 lg:grid-cols-2"><form className={box} onSubmit={run}><h2 className="font-serif text-xl">Acoustic series · select 2–32 recordings</h2><Field label="Series name"><input className={input} value={name} onChange={e=>setName(e.target.value)} maxLength={100} required/></Field>
      <div className="my-3 max-h-60 space-y-2 overflow-auto">{state.samples.map(s=><label key={s.id} className="flex items-center gap-2 text-sm"><input type="checkbox" checked={ids.includes(s.id)} onChange={e=>setIds(old=>e.target.checked?[...old,s.id]:old.filter(x=>x!==s.id))}/>{s.name} · {s.source}</label>)}</div>
      <label className="mb-3 flex items-start gap-2 text-xs text-[#6A6052]"><input type="checkbox" checked={matched} onChange={e=>setMatched(e.target.checked)}/>I independently checked that these recordings use matching text (optional human attestation, not software verification).</label>
      <button className={button} disabled={busy||ids.length<2||ids.length>32||!name.trim()}>Analyze recording series</button>
    </form><section className={box}><h2 className="font-serif text-xl">Indian Speech Reliability</h2><p className={`mt-2 ${text}`}>The controlled text benchmark screens amounts, dates, times and other critical values. Actual synthesis and repeated confirmation are gated in the separate research lab; a transcript alone does not confirm speech correctness.</p><button type="button" className={`${button} mt-3`} onClick={()=>navigate("studio")}>Open controlled benchmark</button><p className={`mt-4 ${text}`}>For fresh authorized provider evidence, run the local research console in another terminal (<code>--research</code>) and import saved recordings into your private dataset.</p></section></div>
    {report&&<section className={`${box} mt-5`}><h2 className="font-serif text-xl">{report.name}</h2><p className={text}>Computed from {report.recordings.length} saved recordings. Export this snapshot to preserve the exact selected observations. No performance verdict is inferred.</p>
      <div className="mt-4 grid gap-3 md:grid-cols-3">{Object.entries(report.groups).map(([key,g])=><article key={key} className="min-w-0 rounded-lg border border-[#986443]/20 p-3"><h3 className="font-serif text-lg capitalize">{key}</h3><p className="text-xs">{g.recording_count} recordings · {g.unique_audio_count} unique audio hashes</p>
      {["pauses","breath_candidates","verified_breaths"].map(kind=>{const data=g.regions[kind],d=data.duration_seconds;return <div key={kind} className="mt-3 border-t border-[#986443]/15 pt-3 text-xs"><strong>{titleCase(kind)}</strong><p>Regions: {pretty(data.region_count)} · measured durations: {d.count}</p><p>Mean {pretty(d.mean)}s · SD {pretty(d.stddev)}s</p><p>Range {pretty(d.min)}–{pretty(d.max)}s</p></div>})}<p className="mt-3 text-xs">Median pitch across recordings: {pretty(g.measurements.median_pitch_hz.mean)} Hz (SD {pretty(g.measurements.median_pitch_hz.stddev)})</p></article>)}</div>
      <details className="mt-4 rounded-lg border border-[#986443]/20 p-3 text-xs"><summary className="cursor-pointer font-semibold">Selected recording measurements</summary><div className="mt-2 space-y-2">{report.recordings.map(r=><div key={r.id} className="border-b border-[#986443]/15 py-2"><strong>{r.name} · {r.source}</strong><p>{pretty(r.duration_seconds)} seconds · pitch {pretty(r.metrics.median_pitch_hz)} Hz · {r.analysis_version}</p></div>)}</div></details>
      <ul className="mt-4 list-disc pl-5 text-xs text-[#6A6052]">{report.limitations.map((v,i)=><li key={i}>{v}</li>)}</ul><div className="mt-3 flex flex-wrap gap-2"><button type="button" className={secondary} onClick={()=>saveJSON("shruti-stress-series.json",report)}>Export JSON</button><button type="button" className={secondary} onClick={saveCSV}>Export CSV</button></div>
    </section>}
  </>;
}

export default function Platform({tab, session, navigate, selectSample, sampleId, report, runs}) {
  const [state,setState]=useState({datasets:[],samples:[],profiles:[],comparisons:[]}),[error,setError]=useState(""),[message,setMessage]=useState(""),[busy,setBusy]=useState(false),[loaded,setLoaded]=useState(false);
  async function refresh(signal){try{const d=await readJSON("/api/hub",session?.csrf,undefined,signal);if(!signal?.aborted){setState(d);setLoaded(true);}}catch(e){if(!signal?.aborted)setError(e.message);}}
  useEffect(()=>{if(!session)return;const c=new AbortController();refresh(c.signal);return()=>c.abort();},[session?.csrf]);
  async function act(path,body,success){
    if(!session||busy)return null;setBusy(true);setError("");setMessage("");
    try{const data=await readJSON(path,session.csrf,body);await refresh();setMessage(success);return data;}catch(e){setError(e.message);return null;}finally{setBusy(false);}
  }
  if(!session)return <section className={box}><h1 className="font-serif text-3xl">Private workspace</h1><p className={text}>Start Shruti using the local launcher to enable recording analysis and persistent data. Design preview cannot access local audio or evidence.</p></section>;
  if(!loaded)return <section className={box}><Notice busy={!error} error={error}/><p className={text}>Loading the private workspace. No audio or provider request is made.</p></section>;
  return <><Notice busy={busy} error={error} message={message}/>
    {tab==="overview"&&<Overview state={state} navigate={navigate} session={session} report={report}/>}
    {tab==="hub"&&<Hub state={state} act={act} navigate={navigate} runs={runs} busy={busy} selectSample={selectSample} reportError={setError} csrf={session.csrf}/>}
    {tab==="anatomy"&&<Anatomy state={state} csrf={session.csrf} sampleId={sampleId} selectSample={selectSample} act={act} busy={busy}/>}
    {tab==="stress"&&<Stress state={state} act={act} navigate={navigate} busy={busy}/>}
    {tab==="comparison"&&<Compare state={state} act={act} csrf={session.csrf} busy={busy}/>}
  </>;
}
