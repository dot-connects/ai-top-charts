// Filters on the home page, and copy buttons. The page works without this file.
const chosen = { region: "", kind: "" };
const search = document.querySelector(".search");
const params = new URLSearchParams(location.search);

function apply() {
  const words = search ? search.value.toLowerCase().split(/\s+/).filter(Boolean) : [];
  document.querySelectorAll(".row").forEach((row) => {
    const text = `${row.querySelector("h3").textContent} ${row.querySelector(".what").textContent}`.toLowerCase();
    row.hidden = !words.every((word) => text.includes(word)) || Object.entries(chosen).some(([key, value]) => value && row.dataset[key] !== value);
  });
  document.querySelectorAll("[data-group]").forEach((group) => {
    const shown = group.querySelectorAll(".row:not([hidden])").length;
    group.hidden = !shown;
    const count = group.querySelector("[data-count]");
    if (count) count.textContent = count.textContent.replace(/\d+/, shown);
  });
  const narrowed = Boolean(words.length || chosen.region || chosen.kind);
  if (narrowed) document.querySelectorAll("details[data-group]").forEach((group) => { group.open = true; });
  document.querySelectorAll(".split").forEach((line) => { line.hidden = narrowed; });
  document.querySelector("#none").hidden = Boolean(document.querySelector(".row:not([hidden])"));
  document.querySelectorAll("[data-filter] button").forEach((button) => {
    button.setAttribute("aria-pressed", String(chosen[button.parentElement.dataset.filter] === button.value));
  });
}

if (document.querySelector("[data-filter]")) {
  for (const key of Object.keys(chosen)) {
    if (document.querySelector(`[data-filter="${key}"] button[value="${CSS.escape(params.get(key) || "")}"]`)) chosen[key] = params.get(key) || "";
  }
  search.hidden = false;
  search.addEventListener("input", apply);
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-filter] button");
    if (!button) return;
    chosen[button.parentElement.dataset.filter] = button.value;
    const next = new URLSearchParams(Object.entries(chosen).filter(([, value]) => value));
    history.replaceState(null, "", `${next}` ? `?${next}` : location.pathname);
    apply();
  });
  apply();
}

document.querySelectorAll("[data-copy]").forEach((button) => {
  const label = button.textContent;
  button.addEventListener("click", async () => {
    const field = button.previousElementSibling;
    try {
      await navigator.clipboard.writeText(field.value);
      button.textContent = document.documentElement.lang === "ko" ? "복사했어요" : "Copied";
    } catch {
      field.select();
      button.textContent = document.documentElement.lang === "ko" ? "글을 선택했어요. 복사해 주세요" : "Selected. Copy it now";
    }
    setTimeout(() => { button.textContent = label; }, 2500);
  });
});

// Bring the current tab into view when the row of tabs is wider than the phone.
document.querySelectorAll(".tabs [aria-current]").forEach((tab) => {
  tab.parentElement.scrollLeft = tab.offsetLeft - tab.parentElement.offsetLeft - 16;
});
