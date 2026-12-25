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
