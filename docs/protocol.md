# Research protocol — locked principles

Question: **How do controlled changes in textual representation affect preservation of critical information during Indian-language speech synthesis?**

## Design

Start with one Hindi baseline/variant pair, one fixed speaker, neutral delivery. The draft has ten cases (66 original sentences); P06 is held because a phone-like identifier needs a demonstrably fictional replacement and independent review. Others remain drafts until a fluent human reviewer verifies each exact sentence and the typed expected role. Context adds a distractor, so it is analyzed separately from single-format changes. No hidden changes to pace, pitch, sample rate, speaker or punctuation except the designated intervention. Do not present all draft examples as eligible.

After verified access and review, screen 1 speaker first; if timing and free credit budget permit, expand to up to 30 base cases × 7 representations × 3 speakers. Counts are actual eligible baseline/variant pairs, not a promised 630-clip run. Record every run, including execution errors and warnings, with a fresh ID, UTC time, private model/voice and settings, audio checksum, raw ASR, typed result and human verdict. Compare near-in-time clips. No cache reuse or retry of an uncertain charged request. Stop at quota or access errors. Budget sufficient for fresh repeats before starting expansion; no top-ups or paid calls.

## Screening and controls

- Use verbatim ASR, no keyterms or expected answer prompts. The comparator identifies a target role conservatively. No role or ambiguous parse = unresolved. Typed differing value = suspected mismatch, not proof of speech failure. Typed match = automated pass, not proof of correctness.
- Currency uses exact decimals, INR and separate paise. Date requires explicit date/locale, time requires explicit daypart unless unambiguous 24h, identifiers preserve leading zero, measurement units are exact, acronyms independent. No rounding or numeric conversion of identifiers, no target-driven disambiguation.
- The evaluator is a finite rule set; it will not recognize every Hindi morphology or ASR output. Add regression tests for actual misses and freeze a new evaluator version before rerunning. Never retroactively change results without recording the revision.
- Independent human listening: label raw clip by run ID, gather actual heard text before showing reference or ASR output, then compare with original typed target. Keep uncertainty and reviewer disagreements. Human-recorded controls: 30 correctly spoken and 30 deliberately wrong recordings by consenting adults, with known reference and a separate reviewer; no real identifiers, no real dosage directions, no synthetic voices presented as human controls. Report false alerts and missed errors on resolved controls with raw numerators/denominators. Spot check automated passing clips too. Controls are planned, not yet collected.
- Classify each clip with one of automated pass, suspected mismatch, human-verified pass, human-confirmed speech failure, ambiguous input, unresolved evaluation, API/execution error. The automated and human stages remain separate in the evidence log.

## Pair outcome

Use human-resolved pairs only: A correct/correct, B correct/wrong, C wrong/correct, D wrong/wrong, N=A+B+C+D. Report B/N, C/N and (B−C)/N separately, plus excluded/unresolved counts and their reasons. Shared baselines create dependencies, so counts are descriptive; do not assert statistical significance or broad generalization.

Confirm a regression using five fresh baseline and five fresh variant generations interleaved close in time. If variant failures ≥3/5 and baseline failures ≤1/5, confirmed regression; reverse for improvement; otherwise not confirmed. Any unresolved/incomplete repeat set is unresolved, not a pass. Repeat sampled passing pairs too. Every repeat must actually generate a fresh clip; retain all IDs and checksums.

## Publication

A reproducible public code repository with private environment config; no preview model names, links, or restricted clips. Obtain organizer permission before sharing audio, exact settings, or private logs. Do not make up measurements. Submission is separate from leaderboard updates. Release a report that accurately distinguishes tested results, exclusions and limitations. For nonpublic beta output use private evidence only until authorization.
