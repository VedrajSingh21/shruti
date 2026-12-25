import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import gsap from "gsap";
import { PILOT_CASES } from "./data/pilotCases";
import { MynaMascot, MynaSvg } from "./components/MynaMascot";

const TABS = [
  { id: "studio", label: "Studio" },
  { id: "corpus", label: "Test Cases" },
  { id: "runs", label: "Runs & Audio" },
  { id: "matrix", label: "Reliability Matrix" },
  { id: "report", label: "Report" },
];

function checkTranscript(expectedText, inputText) {
  const clean = inputText.trim();
  if (!clean) {
    return { kind: "empty", title: "Waiting for text", detail: "Type or paste a Hindi/English transcript to check it." };
  }
  const digitsExpected = expectedText.match(/\d+(?:\.\d+)?/g) || [];
  const normalized = clean.replace(/,/g, "");
  if (digitsExpected.length > 0 && digitsExpected.every((d) => normalized.includes(d))) {
    return {
      kind: "pass",
      title: "Expected value present",
      detail: "The target number appears in the text. (Offline text check — real speech still requires listening.)",
    };
  }
  return {
    kind: "mismatch",
    title: "Potential mismatch",
    detail: "The exact expected digits were not found directly. Check if they were spoken in words or mispronounced.",
  };
}

function downloadFile(filename, content, mime) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function App() {
  const shouldReduceMotion = useReducedMotion();
  const [tab, setTab] = useState("studio");
  const [showHelp, setShowHelp] = useState(false);
  const [backendConnected, setBackendConnected] = useState(false);
  const [report, setReport] = useState(null);
  const [mascotState, setMascotState] = useState("idle");
  const [mascotDetail, setMascotDetail] = useState(null);

  const [selectedCaseId, setSelectedCaseId] = useState("P01");
  const [selectedVariant, setSelectedVariant] = useState("number_format");
  const [sandboxInput, setSandboxInput] = useState("");
  const [sandboxResult, setSandboxResult] = useState(null);

  const heroRef = useRef(null);

  useEffect(() => {
    let active = true;
    fetch("/results.json", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active || !data) return;
        setReport(data);
        setBackendConnected(true);
      })
      .catch(() => {
        if (active) setBackendConnected(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (shouldReduceMotion || !heroRef.current) return;
    const ctx = gsap.context(() => {
      gsap.from(".editorial-in", {
        y: 8,
        opacity: 0,
        duration: 0.4,
        stagger: 0.05,
        ease: "power2.out",
      });
    }, heroRef);
    return () => ctx.revert();
  }, [shouldReduceMotion]);

  const selectedCase = PILOT_CASES.find((c) => c.id === selectedCaseId) || PILOT_CASES[0];
  const variantKeys = Object.keys(selectedCase.variants);
  const activeVariantKey = variantKeys.includes(selectedVariant) ? selectedVariant : variantKeys[0];

  const handleCheck = () => {
    setMascotState("analyzing");
    setMascotDetail(null);
    const res = checkTranscript(selectedCase.expected, sandboxInput);
    setSandboxResult(res);
    setMascotState(res.kind === "pass" ? "pass" : res.kind === "mismatch" ? "mismatch" : "idle");
  };

  const eligibleCount = PILOT_CASES.filter((c) => !c.held).length;
  const ttsCount = report?.completed_tts ?? 0;
  const screening = report?.screening ?? { A: 0, B: 0, C: 0, D: 0, N: 0, unresolved: 0 };
  const pct = (num, den) => (den > 0 ? `${((num / den) * 100).toFixed(1)}%` : "—");

  return (
    <div className="paper-grain min-h-screen text-[#292923]">
      <div className="relative z-10 mx-auto max-w-6xl px-5 pb-20 pt-5 md:px-10">
        {/* Top Navigation Bar */}
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-[#986443]/25 pb-4">
          <button
            type="button"
            onClick={() => setTab("studio")}
            className="flex items-center gap-3 text-left"
          >
            <MynaSvg className="h-10 w-10 shrink-0" />
            <div>
              <span className="block font-serif text-xl font-bold tracking-tight">
                Shruti <span className="font-normal text-[#986443]">श्रुति</span>
              </span>
              <span className="block text-xs text-[#6A6052]">
                A little bird that listens carefully
              </span>
            </div>
          </button>

          <nav className="flex flex-wrap items-center gap-1" aria-label="Primary">
            {TABS.map((t) => {
              const active = tab === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  aria-current={active ? "page" : undefined}
                  className={`rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    active
                      ? "bg-[#292923] text-[#F5F0E7]"
                      : "text-[#574D40] hover:bg-[#986443]/12 hover:text-[#292923]"
                  }`}
                >
                  {t.label}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setShowHelp((v) => !v)}
              className="text-xs font-semibold text-[#986443] underline underline-offset-4 hover:text-[#6E452C]"
            >
              {showHelp ? "Close guide" : "How it works"}
            </button>
            <MynaMascot state={mascotState} detail={mascotDetail} />
          </div>
        </header>

        {/* Optional Collapsible Guide */}
        <AnimatePresence>
          {showHelp && (
            <motion.section
              initial={shouldReduceMotion ? false : { opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, height: 0 }}
              className="overflow-hidden border-b border-[#986443]/25"
            >
              <div className="grid gap-6 py-5 text-sm md:grid-cols-4">
                <div>
                  <p className="font-serif font-bold text-[#986443]">1. Choose a case</p>
                  <p className="mt-1 text-xs leading-relaxed text-[#6A6052]">
                    Pick any Hindi test sentence in <strong>Studio</strong> or <strong>Test Cases</strong> to
                    see its baseline and format variations.
                  </p>
                </div>
                <div>
                  <p className="font-serif font-bold text-[#986443]">2. Screen &amp; synthesize</p>
                  <p className="mt-1 text-xs leading-relaxed text-[#6A6052]">
                    Compare how a format change affects critical values, or run live Sarvam’s latest TTS model synthesis
                    when the backend is connected.
                  </p>
                </div>
                <div>
                  <p className="font-serif font-bold text-[#986443]">3. Listen blindly</p>
                  <p className="mt-1 text-xs leading-relaxed text-[#6A6052]">
                    In <strong>Runs &amp; Audio</strong>, listen to clips first and record what you heard before
                    seeing the expected text.
                  </p>
                </div>
                <div>
                  <p className="font-serif font-bold text-[#986443]">4. Read &amp; export</p>
                  <p className="mt-1 text-xs leading-relaxed text-[#6A6052]">
                    Inspect A/B/C/D outcomes in <strong>Reliability Matrix</strong> and download a clean
                    report in <strong>Report</strong>.
                  </p>
                </div>
              </div>
            </motion.section>
          )}
        </AnimatePresence>

        {/* Main Workspace */}
        <AnimatePresence mode="wait">
          <motion.main
            key={tab}
            ref={heroRef}
            initial={shouldReduceMotion ? false : { opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={shouldReduceMotion ? { opacity: 0 } : { opacity: 0, y: -4 }}
            transition={{ duration: 0.16 }}
            className="pt-8"
          >
            {tab === "studio" && (
              <div className="space-y-10">
                {/* Editorial Intro + Quiet Status Strip */}
                <div className="editorial-in flex flex-wrap items-end justify-between gap-6 border-b border-[#986443]/20 pb-7">
                  <div className="max-w-2xl">
                    <h1 className="font-serif text-3xl font-normal leading-tight tracking-tight md:text-4xl">
                      Does Indian-language speech preserve what matters?
                    </h1>
                    <p className="mt-2.5 text-sm leading-relaxed text-[#6A6052]">
                      Compare a baseline Hindi sentence against controlled format changes—currency, dates,
                      leading-zero IDs, measurements—and verify whether the critical value survives.
                    </p>
                  </div>
                  <div className="flex gap-6 text-sm">
                    <div>
                      <span className="block font-serif text-2xl">{eligibleCount}/10</span>
                      <span className="text-xs text-[#6A6052]">Eligible draft cases</span>
                    </div>
                    <div className="border-l border-[#986443]/25 pl-6">
                      <span className="block font-serif text-2xl">{ttsCount}</span>
                      <span className="text-xs text-[#6A6052]">Live clips</span>
                    </div>
                    <div className="border-l border-[#986443]/25 pl-6">
                      <span className="block font-serif text-2xl">{screening.N}</span>
                      <span className="text-xs text-[#6A6052]">Verified pairs</span>
                    </div>
                  </div>
                </div>

                {/* Primary Workbench */}
                <div className="editorial-in grid gap-8 lg:grid-cols-12">
                  {/* Left: Script Pair Inspector */}
                  <div className="space-y-5 lg:col-span-7">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <label htmlFor="studio-case" className="block text-xs font-semibold text-[#6A6052]">
                          Test case
                        </label>
                        <select
                          id="studio-case"
                          value={selectedCaseId}
                          onChange={(e) => {
                            setSelectedCaseId(e.target.value);
                            setSandboxResult(null);
                            setMascotState("idle");
                          }}
                          className="mt-1 rounded-lg border border-[#986443]/30 bg-[#FAF6EE] px-3 py-2 text-sm font-medium"
                        >
                          {PILOT_CASES.map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.id} · {c.entity_type} {c.held ? "(Held)" : ""}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div className="text-right">
                        <span className="block text-xs text-[#6A6052]">Expected target</span>
                        <span className="text-sm font-semibold text-[#292923]">
                          {selectedCase.expected}
                        </span>
                      </div>
                    </div>

                    <div className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-5 shadow-xs">
                      <span className="text-xs font-semibold text-[#986443]">
                        Baseline (Devanagari Hindi)
                      </span>
                      <p lang="hi" className="mt-2 text-xl leading-relaxed">
                        {selectedCase.baseline}
                      </p>
                    </div>

                    <div className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-5 shadow-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[#986443]">
                          Controlled variation ({activeVariantKey ? activeVariantKey.replace("_", " ") : "held"})
                        </span>
                      </div>
                      <p lang="hi" className="mt-2 text-xl leading-relaxed">
                        {activeVariantKey
                          ? selectedCase.variants[activeVariantKey]
                          : "Held pending synthetic replacement."}
                      </p>
                      {variantKeys.length > 0 && (
                        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-[#986443]/15 pt-3">
                          {variantKeys.map((k) => (
                            <button
                              key={k}
                              type="button"
                              onClick={() => setSelectedVariant(k)}
                              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                                k === activeVariantKey
                                  ? "bg-[#986443] text-[#FAF6EE]"
                                  : "bg-[#986443]/10 text-[#574D40] hover:bg-[#986443]/20"
                              }`}
                            >
                              {k.replace("_", " ")}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Right: Offline Transcript Check */}
                  <div className="lg:col-span-5">
                    <div className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-5 shadow-xs">
                      <h2 className="font-serif text-lg font-normal">Check a transcript</h2>
                      <p className="mt-1 text-xs leading-relaxed text-[#6A6052]">
                        Paste what you heard (or an ASR transcript) to test Shruti&apos;s check states against{" "}
                        <strong>{selectedCase.id}</strong>.
                      </p>

                      <textarea
                        value={sandboxInput}
                        onChange={(e) => setSandboxInput(e.target.value)}
                        placeholder="e.g., आपकी किस्त 105000 रुपये है।"
                        className="mt-3 min-h-28 w-full rounded-lg border border-[#986443]/30 bg-white/80 p-3 text-sm focus:border-[#986443] focus:outline-none"
                      />

                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={handleCheck}
                          className="rounded-lg bg-[#292923] px-4 py-2 text-xs font-semibold text-[#F5F0E7] hover:bg-[#3B3B33]"
                        >
                          Run check
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setSandboxInput(selectedCase.baseline);
                            setSandboxResult(null);
                          }}
                          className="rounded-lg px-2.5 py-2 text-xs font-medium text-[#6A6052] hover:bg-[#986443]/10"
                        >
                          Use baseline
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setSandboxInput("आपकी किस्त 15000 रुपये है।");
                            setSandboxResult(null);
                          }}
                          className="rounded-lg px-2.5 py-2 text-xs font-medium text-[#6A6052] hover:bg-[#986443]/10"
                        >
                          Test wrong amount
                        </button>
                      </div>

                      {sandboxResult && (
                        <div
                          className={`mt-4 rounded-lg border-l-3 p-3 text-xs leading-relaxed ${
                            sandboxResult.kind === "pass"
                              ? "border-l-[#467A4B] bg-[#E6EFE0]/70 text-[#263C1E]"
                              : sandboxResult.kind === "mismatch"
                              ? "border-l-[#986443] bg-[#F9E3DA]/70 text-[#682918]"
                              : "border-l-[#E4B343] bg-[#FBF1D4]/70 text-[#5C430E]"
                          }`}
                        >
                          <strong className="block">{sandboxResult.title}</strong>
                          <span className="mt-0.5 block">{sandboxResult.detail}</span>
                        </div>
                      )}

                      <p className="mt-5 border-t border-[#986443]/15 pt-3 text-[11px] text-[#6A6052]">
                        {backendConnected
                          ? "Local Python backend connected."
                          : "Preview mode — start the local backend with run_shruti.bat --research for live Sarvam’s latest TTS model audio."}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {tab === "corpus" && (
              <div className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                <h2 className="font-serif text-2xl font-normal">Pilot Dataset (P01–P10)</h2>
                <p className="mt-1 text-sm text-[#6A6052]">
                  Click any case to inspect its baseline and variations in the Studio.
                </p>
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-[#986443]/25 text-xs text-[#6A6052]">
                        <th className="py-2.5 pr-4 font-semibold">Case</th>
                        <th className="py-2.5 pr-4 font-semibold">Category</th>
                        <th className="py-2.5 pr-4 font-semibold">Expected value</th>
                        <th className="py-2.5 pr-4 font-semibold">Variants</th>
                        <th className="py-2.5 font-semibold" />
                      </tr>
                    </thead>
                    <tbody>
                      {PILOT_CASES.map((c) => (
                        <tr key={c.id} className="border-b border-[#986443]/15">
                          <td className="py-3 pr-4 font-semibold">{c.id}</td>
                          <td className="py-3 pr-4 capitalize">{c.entity_type.replace(/_/g, " ")}</td>
                          <td className="py-3 pr-4 text-[#6A6052]">{c.expected}</td>
                          <td className="py-3 pr-4">
                            {c.held ? (
                              <span className="text-xs font-semibold text-[#843722]">Held</span>
                            ) : (
                              <span className="text-xs text-[#6A6052]">
                                {Object.keys(c.variants).length}
                              </span>
                            )}
                          </td>
                          <td className="py-3 text-right">
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedCaseId(c.id);
                                setTab("studio");
                              }}
                              className="text-xs font-semibold text-[#986443] hover:underline"
                            >
                              Open in Studio
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {tab === "runs" && (
              <div className="grid gap-6 md:grid-cols-2">
                <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                  <h2 className="font-serif text-2xl font-normal">
                    Synthesis &amp; ASR Runs ({report?.run_records ?? 0})
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-[#6A6052]">
                    {(report?.run_records ?? 0) === 0
                      ? "No live Sarvam’s latest TTS model clips have been generated yet. Once you approve a pair and run synthesis via the backend, every clip, SHA-256 checksum, and verbatim Saaras v4 transcript is logged here."
                      : `${report.run_records} live runs recorded in the evidence ledger.`}
                  </p>
                </section>
                <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                  <h2 className="font-serif text-2xl font-normal">Blind Listening</h2>
                  <p className="mt-2 text-sm leading-relaxed text-[#6A6052]">
                    Listeners play an unlabelled clip first and write what they heard before seeing the
                    script or ASR result.
                  </p>
                  <audio controls className="mt-4 w-full" />
                </section>
              </div>
            )}

            {tab === "matrix" && (
              <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                <h2 className="font-serif text-2xl font-normal">Matched-Pair Reliability Matrix</h2>
                <p className="mt-1 text-sm text-[#6A6052]">
                  Human-resolved baseline vs. variant pairs only (N = A + B + C + D).
                </p>
                <div className="mt-5 grid gap-4 sm:grid-cols-4">
                  <div className="border-t-2 border-[#467A4B] pt-3">
                    <span className="block font-serif text-3xl">{screening.A}</span>
                    <span className="text-xs text-[#6A6052]">A · Both correct</span>
                  </div>
                  <div className="border-t-2 border-[#986443] pt-3">
                    <span className="block font-serif text-3xl">{screening.B}</span>
                    <span className="text-xs text-[#6A6052]">B · Regression</span>
                  </div>
                  <div className="border-t-2 border-[#E4B343] pt-3">
                    <span className="block font-serif text-3xl">{screening.C}</span>
                    <span className="text-xs text-[#6A6052]">C · Improvement</span>
                  </div>
                  <div className="border-t-2 border-[#292923] pt-3">
                    <span className="block font-serif text-3xl">{screening.D}</span>
                    <span className="text-xs text-[#6A6052]">D · Both wrong</span>
                  </div>
                </div>
                <div className="mt-6 flex flex-wrap gap-8 border-t border-[#986443]/20 pt-4 text-sm">
                  <div>
                    <span className="text-xs text-[#6A6052]">Regression rate (B/N): </span>
                    <strong>{pct(screening.B, screening.N)}</strong>
                  </div>
                  <div>
                    <span className="text-xs text-[#6A6052]">Improvement rate (C/N): </span>
                    <strong>{pct(screening.C, screening.N)}</strong>
                  </div>
                  <div>
                    <span className="text-xs text-[#6A6052]">Net difference: </span>
                    <strong>{pct(screening.B - screening.C, screening.N)}</strong>
                  </div>
                </div>
              </section>
            )}

            {tab === "report" && (
              <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                <h2 className="font-serif text-2xl font-normal">Export Findings</h2>
                <p className="mt-1 text-sm text-[#6A6052]">
                  Download an aggregate JSON or Markdown report without credentials or private keys.
                </p>
                <div className="mt-5 flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      const payload = report || {
                        status: "preview_only",
                        pilot_cases: PILOT_CASES.length,
                        live_runs: 0,
                      };
                      downloadFile("shruti-summary.json", JSON.stringify(payload, null, 2), "application/json");
                      setMascotState("completed", "Exported summary JSON.");
                    }}
                    className="rounded-lg bg-[#292923] px-4 py-2.5 text-xs font-semibold text-[#F5F0E7] hover:bg-[#3B3B33]"
                  >
                    Download JSON
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      const md = `# Shruti — Speech Reliability Report\n\n- Backend connected: ${backendConnected}\n- Pilot cases: ${PILOT_CASES.length} (P06 held)\n- Live TTS runs: ${ttsCount}\n`;
                      downloadFile("shruti-report.md", md, "text/markdown");
                      setMascotState("completed", "Exported Markdown report.");
                    }}
                    className="rounded-lg bg-[#986443] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#6E452C]"
                  >
                    Download Markdown
                  </button>
                </div>
              </section>
            )}
          </motion.main>
        </AnimatePresence>
      </div>
    </div>
  );
}
