"use strict";
const baseline = document.querySelector("#baseline");
const variant = document.querySelector("#variant");
const script = document.querySelector("#script-text");
const reveal = document.querySelector("#reveal");
const expected = document.querySelector("#expected");

function selectRepresentation(isVariant) {
  baseline.setAttribute("aria-pressed", String(!isVariant));
  variant.setAttribute("aria-pressed", String(isVariant));
  script.textContent = isVariant ? "आपकी किस्त ₹100 है।" : "आपकी किस्त सौ रुपये है।";
  expected.hidden = true;
  reveal.setAttribute("aria-expanded", "false");
  reveal.textContent = "Reveal expected meaning";
}

baseline.addEventListener("click", () => selectRepresentation(false));
variant.addEventListener("click", () => selectRepresentation(true));
reveal.addEventListener("click", () => {
  expected.hidden = !expected.hidden;
  reveal.setAttribute("aria-expanded", String(!expected.hidden));
  reveal.textContent = expected.hidden ? "Reveal expected meaning" : "Hide expected meaning";
});

const paths = {
  engineer: ["Understand a voice recording", "Start with consenting audio or built-in artificial calibration signals. No live provider key is needed.", "Create a private dataset in Shruti Hub.", "Inspect waveform, pitch and regions in Voice Anatomy.", "Compare measured recordings and export a report."],
  researcher: ["Make your measurements reproducible", "Keep the sample source, analysis settings, annotations and evidence separate from assumptions.", "Create a dataset and add matched consenting recordings.", "Review candidate breath regions by actual listening.", "Analyze repeated recordings in Voice Stress Lab and export distributions."],
  developer: ["Test the information that must survive", "Use a fictional case to check amounts, dates or identifiers before evaluating actual speech.", "Explore the written example below or open a Reliability Benchmark case.", "Check equivalent scripts and save typed transcript outcomes.", "When authorized, use the separate research console for actual synthesis and independent listening."],
};

for (const [role, path] of Object.entries(paths)) {
  document.querySelector("#role-" + role).addEventListener("click", () => {
    for (const key of Object.keys(paths)) document.querySelector("#role-" + key).setAttribute("aria-pressed", String(key === role));
    document.querySelector("#journey-title").textContent = path[0];
    document.querySelector("#journey-description").textContent = path[1];
    for(let i=1;i<=3;i++) document.querySelector("#journey-step-" + i).textContent = path[i+1];
  });
}

for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    const commands = document.getElementById(button.dataset.copy).textContent;
    const status = document.querySelector("#copy-status");
    try {
      await navigator.clipboard.writeText(commands);
      status.textContent = "Commands copied.";
    } catch {
      status.textContent = "Select the commands and copy them manually.";
    }
  });
}
