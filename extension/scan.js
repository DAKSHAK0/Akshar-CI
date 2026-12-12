// The last expression is the value returned by chrome.scripting.executeScript.
(() => {
  "use strict";
  const supported = /[\p{Script=Devanagari}\p{Script=Bengali}\p{Script=Gujarati}\p{Script=Tamil}\p{Script=Telugu}]/u;
  const nodes = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const elements = new Set();
  let visited = 0;
  let limited = false;
  while (nodes.nextNode()) {
    if (++visited > 10000 || elements.size >= 500) {
      limited = true;
      break;
    }
    const node = nodes.currentNode;
    const target = node.parentElement;
    if (!target || target.isContentEditable ||
        target.closest("script, style, noscript, template, input, textarea, select, [contenteditable]")) {
      continue;
    }
    if (supported.test(node.data)) elements.add(target);
  }

  // Structural selectors avoid copying page text, IDs or class names into the popup.
  function selectorFor(element) {
    const parts = [];
    for (let node = element; node && node !== document.body; node = node.parentElement) {
      let index = 1;
      for (let sibling = node.previousElementSibling; sibling; sibling = sibling.previousElementSibling) {
        index++;
      }
      parts.unshift(`${CSS.escape(node.localName)}:nth-child(${index})`);
    }
    return ["body", ...parts].join(" > ");
  }

  function inspect(element) {
    const style = getComputedStyle(element);
    // The inherited fill overrides color. Computed paints can use comma or slash alpha.
    const paint = style.webkitTextFillColor || style.color;
    const transparent = /^(?:rgba|hsla)\([^)]*,\s*0(?:\.0+)?%?\s*\)$|\/\s*0(?:\.0+)?%?\s*\)$/i.test(paint);
    if (style.visibility !== "visible" || parseFloat(style.fontSize) === 0 || transparent) {
      return { reasons: ["Hidden text"], detail: "Check visibility, font size and text color." };
    }
    const reasons = new Set();
    const details = new Set();
    const range = document.createRange();
    for (const node of element.childNodes) {
      if (node.nodeType !== Node.TEXT_NODE || !supported.test(node.data)) continue;
      range.selectNodeContents(node);
      const text = range.getBoundingClientRect();
      for (let box = element; box; box = box.parentElement) {
        const css = getComputedStyle(box);
        if (css.display === "none" || css.opacity === "0" || css.contentVisibility === "hidden") {
          return { reasons: ["Hidden text"], detail: "The element or a parent suppresses rendering." };
        }
        if (box === document.documentElement) break;
        if (css.clipPath !== "none") {
          reasons.add("Possible clipping");
          details.add("A clip path is active.");
        }
        if (css.display === "inline" || css.display === "contents") continue;
        const rect = box.getBoundingClientRect();
        for (const axis of ["X", "Y"]) {
          const horizontal = axis === "X";
          const hidden = ["hidden", "clip"].includes(css["overflow" + axis]);
          const outside = horizontal
            ? text.left < rect.left - 1 || text.right > rect.right + 1
            : text.top < rect.top - 1 || text.bottom > rect.bottom + 1;
          if (outside && (hidden || box === element)) {
            reasons.add(horizontal ? "Horizontal overflow" : "Vertical overflow");
            details.add(hidden ? "Text extends beyond a clipping boundary." : "Text extends beyond its element.");
          }
        }
      }
      if (node.data.includes("\uFFFD")) {
        reasons.add("Replacement character");
        details.add("Check source encoding for U+FFFD.");
      }
    }
    return { reasons: [...reasons], detail: [...details].join(" ") };
  }

  const findings = [];
  let flagged = 0;
  for (const element of elements) {
    const finding = inspect(element);
    if (!finding.reasons.length) continue;
    flagged++;
    if (findings.length < 50) findings.push({ selector: selectorFor(element), ...finding });
  }
  return { checked: elements.size, flagged, limited, width: window.innerWidth, findings };
})()
