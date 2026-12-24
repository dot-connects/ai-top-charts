// Filters on the home page, and copy buttons. The page works without this file.
const chosen = { region: "", kind: "" };
const params = new URLSearchParams(location.search);

function apply() {
  document.querySelectorAll(".row").forEach((row) => {
    row.hidden = Object.entries(chosen).some(([key, value]) => value && row.dataset[key] !== value);
  });
  document.querySelectorAll("[data-group]").forEach((group) => {
    const shown = group.querySelectorAll(".row:not([hidden])").length;
    group.hidden = !shown;
    const count = group.querySelector("[data-count]");
    if (count) count.textContent = count.textContent.replace(/\d+/, shown);
  });
  document.querySelectorAll("[data-filter] button").forEach((button) => {
    button.setAttribute("aria-pressed", String(chosen[button.parentElement.dataset.filter] === button.value));
  });
}

if (document.querySelector("[data-filter]")) {
  for (const key of Object.keys(chosen)) {
    if (document.querySelector(`[data-filter="${key}"] button[value="${CSS.escape(params.get(key) || "")}"]`)) chosen[key] = params.get(key) || "";
  }
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-filter] button");
    if (!button) return;
    chosen[button.parentElement.dataset.filter] = button.value;
    const next = new URLSearchParams(Object.entries(chosen).filter(([, value]) => value));
    history.replaceState(null, "", next.size ? `?${next}` : location.pathname);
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
