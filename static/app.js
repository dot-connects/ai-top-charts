// Apple devices get the App Store link where both stores exist.
if (/iPhone|iPad|Macintosh/.test(navigator.userAgent)) for (const a of document.querySelectorAll("a[data-ios]")) a.href = a.dataset.ios;

// Content plays in place through the platform's own embed; without this script the link simply opens the original.
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-frame]");
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  const box = document.createElement("dialog"), frame = document.createElement("iframe"), close = document.createElement("button");
  box.dataset.shape = a.dataset.shape;
  frame.src = a.dataset.frame;
  frame.allow = "autoplay; encrypted-media; fullscreen; picture-in-picture";
  frame.referrerPolicy = "strict-origin-when-cross-origin";
  frame.title = a.closest("li").querySelector("h3").textContent;
  close.textContent = document.documentElement.lang === "ko" ? "닫기" : "Close";
  close.onclick = () => box.close();
  box.onclick = (ev) => ev.target === box && box.close();
  box.onclose = () => { box.remove(); a.focus(); };
  box.append(frame, close);
  document.body.append(box);
  box.showModal();
});

const ko = document.documentElement.lang === "ko";
const root = document.documentElement.dataset.root;
const keep = {
  get(box, k) { try { return JSON.parse(box.getItem(k)); } catch { return null; } },
  set(box, k, v) { try { box.setItem(k, JSON.stringify(v)); } catch { /* private mode: the page works without it */ } },
};

// Remember the order of the chart a visitor leaves from, so the product page can lead on to the next one.
document.addEventListener("click", (e) => {
  const link = e.target.closest('a[href*="s/"], a[data-start]');
  const chart = link && (link.closest("ol[data-chart]") || (link.dataset.start && document.querySelector(`ol[data-chart="${link.dataset.start}"]`)));
  if (!chart) return;
  keep.set(sessionStorage, "flow", {
    title: chart.dataset.title, href: location.pathname, lang: document.documentElement.lang,
    items: [...chart.querySelectorAll("li[data-id]")].map((li) => [li.dataset.id, li.querySelector("h3 a").textContent]),
  });
});

const record = document.querySelector(".record");
if (record) {
  const flow = keep.get(sessionStorage, "flow");
  const at = flow && flow.lang === document.documentElement.lang ? flow.items.findIndex(([id]) => id === record.dataset.id) : -1;
  if (at >= 0) {
    const back = record.querySelector(".back"), next = flow.items[at + 1];
    back.textContent = flow.title;
    back.href = flow.href;
    for (const a of record.querySelectorAll(".next")) {
      if (next) { a.textContent = (ko ? "다음: " : "Next: ") + next[1]; a.href = `../${next[0]}/`; }
      else { a.textContent = flow.title; a.href = flow.href; }
    }
  }
  const share = record.querySelector("[data-share]");
  if (navigator.share) {
    share.hidden = false;
    share.onclick = () => navigator.share({ title: document.title, url: location.href }).catch(() => {});
  }
}

// Open a random ranked site. The tab opens at once, inside the click, or the browser would block it.
for (const b of document.querySelectorAll("[data-lucky]")) b.onclick = async () => {
  const tab = window.open("", "_blank");
  try {
    const all = await (await fetch(root + "try.json")).json();
    tab.opener = null;
    tab.location = all[Math.floor(Math.random() * all.length)];
  } catch { tab?.close(); }
};

// What entered a chart since the last visit. The date never leaves this browser.
const today = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10);
const seen = keep.get(localStorage, "seen") || {};
const last = seen.day === today ? seen.before : seen.day;
if (seen.day !== today) keep.set(localStorage, "seen", { day: today, before: seen.day });
if (last) {
  for (const li of document.querySelectorAll("li[data-in]")) if (li.dataset.in > last) li.classList.add("fresh");
  const news = document.querySelector("[data-news]");
  if (news && news.dataset.news > last) {
    const d = new Date(last + "T00:00:00Z"), opt = { month: ko ? "long" : "short", day: "numeric", timeZone: "UTC" };
    const day = d.toLocaleDateString(ko ? "ko-KR" : "en-GB", opt);
    news.querySelector("[data-changed]").textContent = ko ? `${day}에 본 뒤 바뀐 것` : `Since your visit on ${day}`;
  }
}

// YouTube figures may be shown for 30 days at most, even if this page is never rebuilt.
for (const p of document.querySelectorAll("[data-until]")) if (p.dataset.until < today) p.remove();

const form = document.querySelector("[data-search]");
if (form) {
  const box = form.elements.q, cells = [...document.querySelectorAll(".grid li")].map((li) => [li, li.textContent.toLowerCase()]);
  const show = () => {
    const words = box.value.toLowerCase().split(/\s+/).filter(Boolean);
    let n = 0;
    for (const [li, text] of cells) n += !(li.hidden = !words.every((w) => text.includes(w)));
    document.querySelector("[data-none]").hidden = n > 0;
  };
  box.value = new URLSearchParams(location.search).get("q") || "";
  box.oninput = show;
  form.onsubmit = (e) => { e.preventDefault(); show(); };
  show();
  if (matchMedia("(pointer: fine)").matches) box.focus();
}
