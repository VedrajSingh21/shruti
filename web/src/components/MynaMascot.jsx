import { useEffect, useRef } from "react";
import { motion, useReducedMotion } from "framer-motion";
import gsap from "gsap";

export const MASCOT_STATES = {
  idle: { label: "Idle", desc: "Calm and attentive — ready to inspect." },
  generating: { label: "Generating speech", desc: "Waiting for synthesis response." },
  analyzing: { label: "Analyzing", desc: "Screening critical values against expected target." },
  pass: { label: "Automated pass", desc: "Text screen matched; human listening still required." },
  mismatch: { label: "Suspected mismatch", desc: "Curious — value differed; check audio evidence." },
  review_needed: { label: "Human review needed", desc: "Attention on audio controls — blind listening pending." },
  completed: { label: "Experiment completed", desc: "Human verdicts recorded for current runs." },
};

export function MynaSvg({ className = "w-10 h-10" }) {
  return (
    <svg viewBox="0 0 80 80" className={className} role="img" aria-label="Shruti the myna bird">
      <path d="M15 56L6 61l15-22" fill="#292923" />
      <ellipse cx="38" cy="49" rx="24" ry="20" fill="#986443" />
      <path d="M20 53q12-16 29 2q-7 13-24 11" fill="#654b3a" />
      <path d="M24 52l13 7 7-8" stroke="#f5f0e7" strokeWidth="5" fill="none" />
      <circle cx="51" cy="29" r="19" fill="#292923" />
      <path d="M63 26l14 6-14 6z" fill="#e4b343" />
      <circle cx="57" cy="27" r="6" fill="#e4b343" />
      <circle cx="58" cy="27" r="2.6" fill="#292923" />
      <path d="M34 66v7m12-7v7m-17 0h10m3 0h10" stroke="#e4b343" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function MynaMascot({ state = "idle", detail }) {
  const shouldReduceMotion = useReducedMotion();
  const waveRef = useRef(null);
  const info = MASCOT_STATES[state] || MASCOT_STATES.idle;

  useEffect(() => {
    if (shouldReduceMotion || !waveRef.current) return;
    const bars = waveRef.current.querySelectorAll("span");
    if (state === "generating" || state === "analyzing") {
      const ctx = gsap.context(() => {
        gsap.to(bars, {
          scaleY: 1.8,
          duration: 0.45,
          stagger: { each: 0.08, repeat: -1, yoyo: true },
          ease: "sine.inOut",
        });
      }, waveRef);
      return () => ctx.revert();
    }
    gsap.set(bars, { scaleY: 1 });
  }, [state, shouldReduceMotion]);

  const birdVariants = {
    idle: { rotate: 0, y: 0 },
    generating: { y: shouldReduceMotion ? 0 : -2, rotate: 0 },
    analyzing: { y: shouldReduceMotion ? 0 : -2, rotate: 2 },
    pass: { rotate: 0, scale: 1 },
    mismatch: { rotate: shouldReduceMotion ? 0 : -7 },
    review_needed: { rotate: shouldReduceMotion ? 0 : 7 },
    completed: { rotate: 0, y: 0 },
  };

  return (
    <div
      data-state={state}
      className="flex min-w-0 max-w-full items-center gap-3 rounded-full border border-[#DED2BC] bg-[#FFFCF6] py-2 pl-2.5 pr-4 shadow-xs"
    >
      <motion.div
        animate={birdVariants[state] || birdVariants.idle}
        transition={{ duration: 0.28, ease: "easeOut" }}
        className="shrink-0"
      >
        <MynaSvg className="h-10 w-10" />
      </motion.div>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <strong className="text-xs font-bold uppercase tracking-wider text-[#292923]">
            {info.label}
          </strong>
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
