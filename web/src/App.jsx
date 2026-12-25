import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import gsap from "gsap";
import { PILOT_CASES, mapPilotCases } from "./data/pilotCases";
import { MynaMascot, MynaSvg } from "./components/MynaMascot";
import Platform from "./components/Platform";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "anatomy", label: "Voice Anatomy" },
  { id: "hub", label: "Shruti Hub" },
  { id: "stress", label: "Voice Stress Lab" },
  { id: "studio", label: "Reliability Benchmark" },
  { id: "comparison", label: "Comparison Lab" },
  { id: "corpus", label: "Test Cases" },
  { id: "runs", label: "Runs & Audio" },
  { id: "matrix", label: "Reliability Matrix" },
  { id: "report", label: "Report" },
];

const TEXT_STATUS = {
  automated_pass: { kind: "pass", title: "Critical values match" },
  suspected_mismatch: { kind: "mismatch", title: "Potential mismatch" },
  unresolved_evaluation: { kind: "unresolved", title: "Cannot resolve the exact value" },
  ambiguous_input: { kind: "unresolved", title: "Ambiguous input" },
};

async function requestJson(path, options = {}) {
  const response = await fetch(path, { cache: "no-store", ...options });
  const type = response.headers.get("content-type") || "";
  if (!type.includes("application/json")) throw new Error("Local Studio backend is unavailable.");
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Local request was rejected.");
  return data;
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
  const [tab, setTab] = useState("overview");
  const [platformSample, setPlatformSample] = useState("");
  const [showHelp, setShowHelp] = useState(false);
  const [backendConnected, setBackendConnected] = useState(false);
  const [report, setReport] = useState(null);
  const [runs, setRuns] = useState([]);
  const [session, setSession] = useState(null);
  const [saved, setSaved] = useState({count: 0, recent: []});
  const [checking, setChecking] = useState(false);
  const [fictional, setFictional] = useState(false);
  const [transcriptArm, setTranscriptArm] = useState("baseline");
  const [backendError, setBackendError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [mascotState, setMascotState] = useState("idle");
  const [mascotDetail, setMascotDetail] = useState(null);

  const [selectedCaseId, setSelectedCaseId] = useState("P01");
  const [selectedVariant, setSelectedVariant] = useState("number_format");
  const [sandboxInput, setSandboxInput] = useState("");
  const [sandboxResult, setSandboxResult] = useState(null);

  const heroRef = useRef(null);

  async function refreshBackend(signal) {
    setRefreshing(true);
    try {
      const [state, evidence] = await Promise.all([
        requestJson("/api/studio", { signal }),
        requestJson("/api/runs", { signal }),
      ]);
      if (signal?.aborted) return;
      setSession(state);
      setSaved(state.saved);
      setReport(evidence.report);
      setRuns(evidence.runs);
      setBackendConnected(true);
      setBackendError("");
    } catch (error) {
      if (signal?.aborted) return;
      setBackendConnected(false);
      setSession(null);
      setReport(null);
      setRuns([]);
      setBackendError(error.message);
    } finally {
      if (!signal?.aborted) setRefreshing(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    refreshBackend(controller.signal);
    return () => controller.abort();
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

  const pilotCases = session?.pilot_ready && session.cases?.length ? mapPilotCases(session.cases) : PILOT_CASES;
  const selectedCase = pilotCases.find((c) => c.id === selectedCaseId) || pilotCases[0];
  const variantKeys = Object.keys(selectedCase.variants);
  const activeVariantKey = variantKeys.includes(selectedVariant) ? selectedVariant : variantKeys[0];

  const handleCheck = async () => {
    if (!session?.pilot_ready || selectedCase.held || !fictional || !sandboxInput.trim() || checking) return;
    setChecking(true);
    setMascotState("analyzing");
    setMascotDetail(null);
    setSandboxResult(null);
    try {
      const data = await requestJson("/api/check", {
        method: "POST",
        body: new URLSearchParams({
          csrf: session.csrf,
          case: selectedCase.id,
          representation: transcriptArm === "baseline" ? "baseline" : activeVariantKey,
          transcript: sandboxInput,
          fictional: "yes",
          dataset_sha256: session.dataset_sha256,
        }),
      });
      const status = TEXT_STATUS[data.result.status] || TEXT_STATUS.unresolved_evaluation;
      setSandboxResult({ ...status, results: data.result.results, detail: "Saved offline text comparison. Independent listening remains necessary." });
      setSaved(data.saved);
      setMascotState(status.kind === "pass" ? "pass" : status.kind === "mismatch" ? "mismatch" : "review_needed");
    } catch (error) {
      setSandboxResult({ kind: "unresolved", title: "Check not saved", detail: error.message, results: [] });
      setMascotState("idle");
    } finally {
      setChecking(false);
    }
  };

  function chooseCase(id) {
    setSelectedCaseId(id);
    setSelectedVariant("number_format");
    setSandboxInput("");
    setSandboxResult(null);
    setTranscriptArm("baseline");
    setMascotState("idle");
  }

  const eligibleCount = pilotCases.filter((c) => !c.held).length;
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
            onClick={() => setTab("overview")}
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

          <div className="flex min-w-0 max-w-full flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => setShowHelp((v) => !v)}
              className="text-xs font-semibold text-[#986443] underline underline-offset-4 hover:text-[#6E452C]"
            >
              {showHelp ? "Close guide" : "How it works"}
            </button>
            <a href="/library" className="text-xs font-semibold text-[#986443] underline underline-offset-4">My projects</a>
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
                    Compare how a format change affects critical values with the local typed checker.
                    Live synthesis remains in the separately enabled research console.
                  </p>
                </div>
                <div>
                  <p className="font-serif font-bold text-[#986443]">3. Listen blindly</p>
                  <p className="mt-1 text-xs leading-relaxed text-[#6A6052]">
                    Inspect saved clips in <strong>Runs &amp; Audio</strong>. For independent listening, open
                    the separate research console’s blind workspace before inspecting a run.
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
            {["overview", "anatomy", "hub", "comparison", "stress"].includes(tab) && (
              <Platform tab={tab} session={session} navigate={setTab} selectSample={setPlatformSample} sampleId={platformSample} report={report} runs={runs}/>
            )}

            {tab === "studio" && (
              <div className="space-y-10">
                {backendError && <p className="text-xs text-[#6A6052]" role="status">Design preview: {backendError}</p>}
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
                  <div className="flex flex-wrap gap-4 text-sm sm:gap-6">
                    <div>
                      <span className="block font-serif text-2xl">{eligibleCount}/{pilotCases.length}</span>
                      <span className="text-xs text-[#6A6052]">Eligible draft cases</span>
                    </div>
                    <div className="border-l border-[#986443]/25 pl-6">
                      <span className="block font-serif text-2xl">{report ? ttsCount : "—"}</span>
                      <span className="text-xs text-[#6A6052]">Live clips</span>
                    </div>
                    <div className="border-l border-[#986443]/25 pl-6">
                      <span className="block font-serif text-2xl">{report ? screening.N : "—"}</span>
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
                          disabled={checking}
                          onChange={(e) => chooseCase(e.target.value)}
                          className="mt-1 max-w-full rounded-lg border border-[#986443]/30 bg-[#FAF6EE] px-3 py-2 text-sm font-medium"
                        >
                          {pilotCases.map((c) => (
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
                              disabled={checking}
                              onClick={() => {
                                setSelectedVariant(k);
                                setSandboxResult(null);
                              }}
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
                        disabled={checking || selectedCase.held}
                        maxLength={2000}
                        aria-label="Fictional transcript"
                        onChange={(e) => { setSandboxInput(e.target.value); setSandboxResult(null); }}
                        placeholder="e.g., आपकी किस्त 105000 रुपये है।"
                        className="mt-3 min-h-28 w-full rounded-lg border border-[#986443]/30 bg-white/80 p-3 text-sm focus:border-[#986443] focus:outline-none"
                      />

                      <label className="mt-3 block text-xs font-semibold text-[#6A6052]">Transcript represents
                        <select value={transcriptArm} disabled={checking || selectedCase.held}
                          onChange={(e) => { setTranscriptArm(e.target.value); setSandboxResult(null); }}
                          className="mt-1 block w-full rounded-lg border border-[#986443]/30 bg-white/80 px-2 py-2 text-sm">
                          <option value="baseline">Baseline</option>
                          {activeVariantKey && <option value="variant">Selected variation ({activeVariantKey.replace("_", " ")})</option>}
                        </select>
                      </label>
                      <label className="mt-3 flex items-start gap-2 text-xs leading-relaxed text-[#6A6052]">
                        <input type="checkbox" checked={fictional} disabled={checking} onChange={(e) => setFictional(e.target.checked)} />
                        I confirm the transcript is fictional and contains no personal data, real identifiers or credentials.
                      </label>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={handleCheck}
                          disabled={!session?.pilot_ready || selectedCase.held || !fictional || !sandboxInput.trim() || checking}
                          className="rounded-lg bg-[#292923] px-4 py-2 text-xs font-semibold text-[#F5F0E7] hover:bg-[#3B3B33] disabled:cursor-not-allowed disabled:opacity-40"
                        >
                          {checking ? "Checking…" : "Run check"}
                        </button>
                        <button
                          type="button"
                          disabled={checking || selectedCase.held}
                          onClick={() => {
                            setSandboxInput(selectedCase.baseline);
                            setTranscriptArm("baseline");
                            setSandboxResult(null);
                          }}
                          className="rounded-lg px-2.5 py-2 text-xs font-medium text-[#6A6052] hover:bg-[#986443]/10"
                        >
                          Use baseline
                        </button>
                        <button
                          type="button"
                          disabled={checking || selectedCase.held || !activeVariantKey}
                          onClick={() => {
                            setSandboxInput(selectedCase.variants[activeVariantKey]);
                            setTranscriptArm("variant");
                            setSandboxResult(null);
                          }}
                          className="rounded-lg px-2.5 py-2 text-xs font-medium text-[#6A6052] hover:bg-[#986443]/10"
                        >
                          Use variation
                        </button>
                      </div>

                      {sandboxResult && (
                        <div
                          role="status"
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
                          {(sandboxResult.results || []).map((r, i) => (
                            <div key={i} className="mt-2 border-t border-current/20 pt-2">
                              <strong>{r.assertion.target_role}</strong> · {r.status.replaceAll("_", " ")}
                              <div>Expected: {r.assertion.expected} {r.assertion.unit || ""}</div>
                              <div>Observed: {r.observed ?? "Unresolved"}</div>
                            </div>
                          ))}
                        </div>
                      )}

                      <p className="mt-5 border-t border-[#986443]/15 pt-3 text-[11px] text-[#6A6052]">
                        {backendConnected && session?.pilot_ready
                          ? `Local Python backend connected · ${saved.count} offline checks saved.`
                          : "Design preview only. Open the app using run_shruti.bat (or run_shruti.sh) for the local checker."}
                      </p>
                    </div>
                  </div>
                </div>
                {!!saved.recent?.length && (
                  <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-5">
                    <h2 className="font-serif text-xl">Recent offline checks</h2>
                    <p className="text-xs text-[#6A6052]">Persisted in local SQLite, separate from real speech evidence.</p>
                    <ul className="mt-3 divide-y divide-[#986443]/15 text-sm">
                      {saved.recent.map((item) => <li key={item.id} className="flex flex-wrap justify-between gap-2 py-2"><span>{item.case_id} · {item.representation.replaceAll("_", " ")}</span><span>{item.status.replaceAll("_", " ")}</span></li>)}
                    </ul>
                  </section>
                )}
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
                      {pilotCases.map((c) => (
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
                              disabled={checking}
                              onClick={() => {
                                chooseCase(c.id);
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
              <div className="space-y-6">
                <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="font-serif text-2xl font-normal">Synthesis &amp; ASR Runs ({report?.run_records ?? "—"})</h2>
                    <button type="button" disabled={refreshing} onClick={() => refreshBackend()} className="rounded-lg border border-[#986443]/30 px-3 py-2 text-xs font-semibold">{refreshing ? "Refreshing…" : "Refresh evidence"}</button>
                  </div>
                  {!backendConnected ? <p className="mt-3 text-sm">Backend unavailable. Start the local app to inspect saved evidence.</p> : runs.length === 0 ? (
                    <p className="mt-3 text-sm text-[#6A6052]">No actual synthesis runs have been recorded yet.</p>
                  ) : <div className="mt-4 divide-y divide-[#986443]/20">
                    {runs.map((run) => <article key={run.run_id} className="grid gap-3 py-4 md:grid-cols-2">
                      <div><h3 className="font-semibold">{run.case_id} · {run.representation.replaceAll("_", " ")}</h3>
                        <p className="text-xs text-[#6A6052]">{run.phase} · {run.run_id.slice(0, 12)}</p>
                        <p className="mt-2 text-xs">Screen: {run.screen_status.replaceAll("_", " ")}</p>
                        <p className="text-xs">Human: {(run.human_status || "pending review").replaceAll("_", " ")}</p>
                        {run.audio_sha256 && <p className="break-all text-[11px] text-[#6A6052]">SHA-256: {run.audio_sha256}</p>}
                      </div>
                      <div>{run.audio_url ? <audio controls preload="none" src={run.audio_url} className="w-full" aria-label={`Play run ${run.run_id.slice(0, 12)}`} /> : <p className="text-sm text-[#6A6052]">No saved audio.</p>}</div>
                    </article>)}
                  </div>}
                </section>
                <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                  <h2 className="font-serif text-2xl font-normal">Independent listening</h2>
                  <p className="mt-2 text-sm text-[#6A6052]">This is the researcher’s labelled evidence view, not a blind listening session. For actual independent review, launch the research console in another terminal with <code>--research</code>, then open Blind listening.</p>
                </section>
              </div>
            )}

            {tab === "matrix" && (
              <section className="rounded-xl border border-[#986443]/25 bg-[#FAF6EE]/90 p-6">
                <h2 className="font-serif text-2xl font-normal">Matched-Pair Reliability Matrix</h2>
                <p className="mt-1 text-sm text-[#6A6052]">
                  Human-resolved baseline vs. variant pairs only (N = A + B + C + D). {report ? `${screening.N} resolved; ${screening.unresolved} unresolved.` : "Evidence backend unavailable."}
                </p>
                <div className="mt-5 grid gap-4 sm:grid-cols-4">
                  <div className="border-t-2 border-[#467A4B] pt-3">
                    <span className="block font-serif text-3xl">{report ? screening.A : "—"}</span>
                    <span className="text-xs text-[#6A6052]">A · Both correct</span>
                  </div>
                  <div className="border-t-2 border-[#986443] pt-3">
                    <span className="block font-serif text-3xl">{report ? screening.B : "—"}</span>
                    <span className="text-xs text-[#6A6052]">B · Regression</span>
                  </div>
                  <div className="border-t-2 border-[#E4B343] pt-3">
                    <span className="block font-serif text-3xl">{report ? screening.C : "—"}</span>
                    <span className="text-xs text-[#6A6052]">C · Improvement</span>
                  </div>
                  <div className="border-t-2 border-[#292923] pt-3">
                    <span className="block font-serif text-3xl">{report ? screening.D : "—"}</span>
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
                  <button type="button" disabled={!report} onClick={() => downloadFile("shruti-summary.json", JSON.stringify(report, null, 2), "application/json")}
                    className="rounded-lg bg-[#292923] px-4 py-2.5 text-xs font-semibold text-[#F5F0E7] disabled:opacity-40">
                    Download JSON
                  </button>
                  {report ? <a href="/report.md" download="shruti-report.md" className="rounded-lg bg-[#986443] px-4 py-2.5 text-xs font-semibold text-white">Download Markdown</a> :
                    <button type="button" disabled className="rounded-lg bg-[#986443] px-4 py-2.5 text-xs font-semibold text-white opacity-40">Download Markdown</button>}
                </div>
              </section>
            )}
          </motion.main>
        </AnimatePresence>
      </div>
    </div>
  );
}
