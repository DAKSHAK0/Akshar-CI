"use strict";

const scan = document.getElementById("scan");
const statusLine = document.getElementById("status");
const issues = document.getElementById("issues");

function showResults({ checked, flagged, limited, width, findings }) {
  const summary = [
    checked ? `${flagged} of ${checked} elements to review at ${width}px.`
            : "No supported text found in the inspected content."
  ];
  if (limited) summary.push("Scan limit reached.");
  if (flagged > findings.length) summary.push(`Showing the first ${findings.length}.`);
  if (flagged) summary.push("Hidden or clipped content may be intentional.");
  statusLine.textContent = summary.join(" ");
  for (const finding of findings) {
    const row = document.createElement("li");
    const heading = document.createElement("strong");
    const evidence = document.createElement("p");
    const selector = document.createElement("code");
    heading.textContent = finding.reasons.join(" · ");
    evidence.textContent = finding.detail;
    selector.textContent = finding.selector;
    row.append(heading, evidence, selector);
    issues.append(row);
  }
}

scan.addEventListener("click", async () => {
  scan.disabled = true;
  issues.replaceChildren();
  statusLine.dataset.state = "busy";
  statusLine.textContent = "Inspecting text…";
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!Number.isInteger(tab?.id)) throw new Error("No active tab");
    const [response] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["scan.js"]
    });
    showResults(response.result);
    statusLine.dataset.state = "ready";
  } catch {
    statusLine.textContent = "Page unavailable. Open a regular web page, wait for it to load and try again.";
    statusLine.dataset.state = "error";
  } finally {
    scan.disabled = false;
    scan.textContent = "Inspect again";
  }
});
