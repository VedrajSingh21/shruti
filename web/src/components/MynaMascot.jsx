import { useEffect, useId, useMemo, useRef } from "react";
import { useWorkspaceReducedMotion } from "./useWorkspaceMotion";
import gsap from "gsap";
// Source-controlled vector artwork, never supplied by a user or provider.
import mynaArt from "../../../docs/assets/myna.svg?raw";

export const MASCOT_STATES = {
  idle: { label: "Idle", desc: "Calm and attentive — ready to inspect." },
  generating: { label: "Generating speech", desc: "Waiting for synthesis response." },
  analyzing: { label: "Analyzing", desc: "Screening critical values against expected target." },
  pass: { label: "Automated pass", desc: "Text screen matched; human listening still required." },
  mismatch: { label: "Suspected mismatch", desc: "Curious — value differed; check audio evidence." },
  review_needed: { label: "Human review needed", desc: "Attention on audio controls — blind listening pending." },
  completed: { label: "Experiment completed", desc: "Human verdicts recorded for current runs." },
};

// Multiple copies exist (brand, status and hero). Keep gradient references local
// to each SVG so a remount cannot cause the other bird to lose its shading.
function scopedArtwork(prefix) {
  return mynaArt.replace(/\bid="(myna-[^"]+)"/g, (_, id) => `id="${prefix}-${id}"`)
    .replace(/url\(#(myna-[^)]+)\)/g, (_, id) => `url(#${prefix}-${id})`);
}

export function MynaSvg({ className = "w-10 h-10", animated = false, state = "idle" }) {
  const instanceId = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const markup = useMemo(() => scopedArtwork(`bird-${instanceId}`), [instanceId]);
  const root = useRef(null);
  const reduced = useWorkspaceReducedMotion();

  useEffect(() => {
    if (!animated || reduced || !root.current) return;
    const host = root.current;
    const parts = Object.fromEntries(["body", "head", "eye", "wing", "tail"].map(name=>[name,host.querySelector(`[data-myna-${name}]`)]));
    if (Object.values(parts).some(part=>!part)) return;
    const loops=[];
    const ctx = gsap.context(()=>{
      gsap.set(parts.body,{svgOrigin:"146 192"});
      gsap.set(parts.head,{svgOrigin:"177 110"});
      gsap.set(parts.eye,{svgOrigin:"205 69"});
      gsap.set(parts.wing,{svgOrigin:"152 128"});
      gsap.set(parts.tail,{svgOrigin:"105 156"});

      // Small, non-synchronized movements mimic a perched bird balancing:
      // the legs and branch remain fixed, and only joints/plumage move.
      loops.push(gsap.to(parts.body,{scaleY:1.017,scaleX:1.006,duration:1.9,yoyo:true,repeat:-1,ease:"sine.inOut"}));
      loops.push(gsap.to(parts.tail,{rotation:2.3,duration:2.45,yoyo:true,repeat:-1,ease:"sine.inOut"}));
      loops.push(gsap.timeline({repeat:-1,repeatDelay:2.4})
        .to(parts.wing,{rotation:-2.8,duration:.4,ease:"sine.inOut"},1.4)
        .to(parts.wing,{rotation:0,duration:.8,ease:"sine.inOut"}));
      loops.push(gsap.timeline({repeat:-1,repeatDelay:2.6})
        .to(parts.eye,{scaleY:.08,duration:.095,ease:"power2.in"},2.1)
        .to(parts.eye,{scaleY:1,duration:.12,ease:"power2.out"},">")
        .to(parts.eye,{scaleY:.08,duration:.09,ease:"power2.in"},4.35)
        .to(parts.eye,{scaleY:1,duration:.14,ease:"power2.out"},">"));
      const head = gsap.timeline({repeat:-1,repeatDelay:1.1});
      if(state==="analyzing" || state==="generating") {
        head.to(parts.head,{rotation:-5,y:-1,duration:.45,ease:"power2.out"})
          .to(parts.head,{rotation:-1,y:0,duration:1.3,ease:"sine.inOut"})
          .to(parts.head,{rotation:-5,y:-1,duration:1.3,ease:"sine.inOut"});
      } else if(state==="mismatch" || state==="review_needed") {
        head.to(parts.head,{rotation:7,duration:.45,ease:"power2.out"})
          .to(parts.head,{rotation:3,duration:1.5,ease:"sine.inOut"})
          .to(parts.head,{rotation:7,duration:1.3,ease:"sine.inOut"});
      } else if(state==="pass" || state==="completed") {
        head.to(parts.head,{rotation:4,y:2,duration:.3,ease:"power2.inOut"})
          .to(parts.head,{rotation:0,y:0,duration:.35,ease:"power2.out"})
          .to(parts.head,{rotation:-2,duration:1.8,ease:"sine.inOut"})
          .to(parts.head,{rotation:0,duration:1,ease:"sine.inOut"});
      } else {
        head.to(parts.head,{rotation:-4,y:-1,duration:.7,ease:"sine.inOut"},1.1)
          .to(parts.head,{rotation:-4,duration:.5})
          .to(parts.head,{rotation:2,y:0,duration:.9,ease:"sine.inOut"})
          .to(parts.head,{rotation:2,duration:.7})
          .to(parts.head,{rotation:0,duration:.8,ease:"sine.inOut"});
      }
      loops.push(head);
    },host);

    // No infinite work while the visual is offscreen or the tab is hidden.
    let visible=true;
    const sync=()=>loops.forEach(t=>t.paused(!visible||document.hidden));
    const observer=typeof IntersectionObserver==="function" ? new IntersectionObserver(entries=>{
      visible=entries[0]?.isIntersecting===true;
      sync();
    },{threshold:0.05}) : null;
    observer?.observe(host);
    document.addEventListener("visibilitychange",sync);
    return ()=>{
      observer?.disconnect();
      document.removeEventListener("visibilitychange",sync);
      ctx.revert();
    };
  },[animated,reduced,state,markup]);

  return <span ref={root} className={`myna-illustration ${className}`} data-myna-animated={animated?"true":"false"}
    dangerouslySetInnerHTML={{__html:markup}}/>;
}

export function MynaMascot({ state = "idle", detail }) {
  const shouldReduceMotion = useWorkspaceReducedMotion();
  const waveRef = useRef(null);
  const info = MASCOT_STATES[state] || MASCOT_STATES.idle;

  useEffect(() => {
    if (shouldReduceMotion || !waveRef.current) return;
    const bars = waveRef.current.querySelectorAll("span");
    if (state === "generating" || state === "analyzing") {
      const ctx = gsap.context(() => {
        gsap.to(bars, {
          scaleY: 1.75, duration: .46,
          stagger: { each: .085, repeat: -1, yoyo: true }, ease: "sine.inOut",
        });
      }, waveRef);
      return () => ctx.revert();
    }
    gsap.set(bars, { scaleY: 1 });
  }, [state, shouldReduceMotion]);

  return (
    <div data-state={state} className="mascot-status flex min-w-0 max-w-full items-center gap-3 rounded-full border border-[#DED2BC] bg-[#FFFCF6] py-2 pl-2.5 pr-4 shadow-xs">
      <MynaSvg animated state={state} className="h-12 w-12 shrink-0"/>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <strong className="text-xs font-bold uppercase tracking-wider text-[#292923]">{info.label}</strong>
          <div ref={waveRef} className="flex h-3 items-center gap-0.5" aria-hidden="true">
            <span className="h-1.5 w-0.5 rounded-full bg-[#E4B343]" />
            <span className="h-2.5 w-0.5 rounded-full bg-[#986443]" />
            <span className="h-1.5 w-0.5 rounded-full bg-[#E4B343]" />
          </div>
        </div>
        <p className="truncate text-xs text-[#6B6458]">{detail || info.desc}</p>
      </div>
    </div>
  );
}
