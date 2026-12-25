import { useState, useEffect, useRef } from "react";
import { AudioWaveform, Download, Play } from "lucide-react";

const labels = {
  quiet_signal: ["Quiet signal", "bg-[#DAD7CD] text-[#3F453D]"],
  periodic_signal: ["Periodic signal", "bg-[#DCE8D8] text-[#263C1E]"],
  noise_like_signal: ["Noise-like signal", "bg-[#F2D9A5] text-[#624416]"],
  unresolved: ["Unresolved", "bg-[#EBD9D1] text-[#682918]"],
};

export default function SignalModelPanel({id, csrf, readJSON, saveJSON, seek}) {
  const [info,setInfo]=useState(null),[report,setReport]=useState(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const active=useRef(null);
  useEffect(()=>{
    const c=new AbortController();
    readJSON("/api/hub/model",csrf,undefined,c.signal).then(data=>{if(!c.signal.aborted)setInfo(data);}).catch(e=>{if(!c.signal.aborted)setError(e.message);});
    return ()=>{c.abort();active.current?.abort();};
  },[csrf,id]);
  async function run(){
    active.current?.abort();
    const c=new AbortController();active.current=c;
    setBusy(true);setError("");setReport(null);
    try{
      const result=await readJSON("/api/hub/model-inspect",csrf,{sample_id:id},c.signal);
      if(!c.signal.aborted)setReport(result);
    }catch(e){if(!c.signal.aborted)setError(e.message);}
    finally{if(!c.signal.aborted)setBusy(false);}
  }
  const evaluation=info?.evaluation?.held_out;
  return <section className="mt-5 min-w-0 rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-5 shadow-xs">
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0"><div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-[#986443]"><AudioWaveform size={15}/> Shruti built-in model</div>
        <h2 className="mt-2 font-serif text-2xl">Signal intelligence</h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#6A6052]">Our original CPU-trained model suggests quiet, periodic and noise-like regions for listening. It cannot identify a breath, a speaker or speech correctness.</p>
      </div>
      <span className="rounded-full bg-[#DCE8D8] px-3 py-1 text-xs font-semibold text-[#263C1E]">Local · no API</span>
    </div>
    {evaluation&&<div className="mt-4 grid gap-2 sm:grid-cols-3">
      <div className="rounded-lg bg-[#F5F0E7] p-3"><p className="font-serif text-xl">{info.training.train_count.toLocaleString()}</p><p className="text-xs text-[#6A6052]">Generated training windows</p></div>
      <div className="rounded-lg bg-[#F5F0E7] p-3"><p className="font-serif text-xl">{evaluation.correct}/{evaluation.count}</p><p className="text-xs text-[#6A6052]">Correct on held-out artificial signals</p></div>
      <div className="rounded-lg bg-[#F5F0E7] p-3"><p className="font-serif text-xl">{evaluation.count-evaluation.accepted}</p><p className="text-xs text-[#6A6052]">Unresolved in calibration test</p></div>
    </div>}
    <p className="mt-3 text-xs leading-relaxed text-[#6A6052]">Synthetic non-speech benchmark only. Accuracy on actual speech is unknown. The model is separate from manual annotations and verified research.</p>
    <div className="mt-4 flex flex-wrap gap-2">
      <button type="button" className="workspace-action" disabled={busy||!info} onClick={run}>{busy?"Analyzing locally…":"Run Signal model"} <AudioWaveform size={16}/></button>
      {report&&<button type="button" className="workspace-secondary" onClick={()=>saveJSON("shruti-signal-report.json",report)}><Download size={15}/> Export model report</button>}
    </div>
    {error&&<p role="alert" className="mt-3 text-sm text-[#682918]">{error}</p>}
    {report&&<div aria-live="polite" className="mt-5">
      <p className="text-sm font-semibold">{report.evaluated_windows} of {report.total_full_windows} full {report.window_ms} ms windows evaluated</p>
      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">{Object.entries(report.counts).map(([k,v])=><div key={k} className={"rounded-lg p-3 "+labels[k][1]}><p className="font-serif text-xl">{v}</p><p className="text-xs">{labels[k][0]}</p></div>)}</div>
      {report.windows.length>0&&<><div role="img" aria-label="Evaluated window pattern sequence" className="mt-4 flex h-5 overflow-hidden rounded-md">{report.windows.map((w,i)=><span key={i} title={labels[w.label][0]} className={labels[w.label][1].split(" ")[0]} style={{flex:1}}/>)}</div>
      <p className="mt-1 text-xs text-[#6A6052]">Sequence of sampled windows, not continuous segmentation.</p>
      <div className="mt-3 max-h-60 overflow-auto divide-y divide-[#986443]/15">{report.windows.map((w,i)=><button key={i} type="button" className="flex w-full flex-wrap items-center justify-between gap-2 rounded px-2 py-2 text-left text-xs hover:bg-[#F5F0E7] focus-visible:outline-2" onClick={()=>seek(w.start_seconds,w.end_seconds)}><span className="flex items-center gap-2"><Play size={13}/>{w.start_seconds.toFixed(2)}–{w.end_seconds.toFixed(2)}s</span><span className={"rounded px-2 py-1 "+labels[w.label][1]}>{labels[w.label][0]}</span><span className="text-[#6A6052]">Score {w.model_score.toFixed(2)}</span></button>)}</div></>}
      <details className="mt-4 text-xs leading-relaxed text-[#6A6052]"><summary className="cursor-pointer font-semibold">Model provenance & limitations</summary><p className="mt-2 break-all">{report.model_id} · {report.model_sha256}</p><ul className="mt-2 list-disc space-y-1 pl-5">{report.warnings.map((w,i)=><li key={i}>{w}</li>)}</ul></details>
    </div>}
  </section>;
}
