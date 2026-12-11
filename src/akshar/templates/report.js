"use strict";
const cards = [...document.querySelectorAll("article")];
const query = document.querySelector("#query");
const filters = [...document.querySelectorAll("[data-field]")];
function applyFilters() {
  const term = query.value.toLowerCase().trim();
  let visible = 0;
  for (const card of cards) {
    const matches = filters.every(filter =>
      !filter.value || filter.value === card.dataset[filter.dataset.field]
    );
    card.hidden = !matches || !card.textContent.toLowerCase().includes(term);
    if (!card.hidden) visible++;
  }
  document.querySelector("#count").textContent = visible + " of " + cards.length + " findings";
}
if (query) {
  query.addEventListener("input", applyFilters);
  for (const filter of filters) filter.addEventListener("change", applyFilters);
  applyFilters();
}
for (const viewer of document.querySelectorAll(".viewer")) {
  const images = viewer.querySelector(".images");
  const mode = viewer.querySelector(".mode");
  const zoom = viewer.querySelector(".zoom");
  const slider = viewer.querySelector(".slider");
  const range = slider.querySelector("input");
  mode.addEventListener("change", () => {
    images.className = "images " + mode.value;
    slider.hidden = mode.value !== "split";
    viewer.querySelector(".legend").hidden = mode.value !== "heat";
  });
  zoom.addEventListener("change", () => images.style.setProperty("--zoom", zoom.value));
  range.addEventListener("input", () => {
    images.style.setProperty("--position", range.value + "%");
    slider.querySelector("output").value = range.value + "%";
  });
}
for (const button of document.querySelectorAll(".copy")) {
  button.addEventListener("click", async () => {
    const code = button.previousElementSibling;
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "Selected for manual copy";
    }
  });
}
document.body.classList.add("ready");
