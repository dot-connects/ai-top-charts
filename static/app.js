// Apple devices get the App Store link where both stores exist.
if (/iPhone|iPad|Macintosh/.test(navigator.userAgent)) for (const a of document.querySelectorAll("a[data-ios]")) a.href = a.dataset.ios;

// Content plays in place through the platform's own embed; without this script the link simply opens the original.
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-frame]");
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  let frame = document.createElement("iframe");
  const box = document.createElement("dialog"), close = document.createElement("button");
  box.dataset.shape = a.dataset.shape;
  const all = [...document.querySelectorAll("a[data-frame]")];
  let at = all.indexOf(a);
  const load = (n) => {
    at = (n + all.length) % all.length;
    const fresh = frame.cloneNode(); // a new frame each time, or every video would add a step to the Back button
    fresh.src = all[at].dataset.frame;
    fresh.title = all[at].closest("li").querySelector("h3").textContent;
    if (frame.parentNode) frame.replaceWith(fresh);
    frame = fresh;
    box.setAttribute("aria-label", fresh.title);
    box.dataset.shape = all[at].dataset.shape;
  };
  frame.allow = "autoplay; encrypted-media; fullscreen; picture-in-picture";
  frame.referrerPolicy = "strict-origin-when-cross-origin";
  const bar = document.createElement("div"), prev = document.createElement("button"), next = document.createElement("button");
  bar.className = "player";
  prev.textContent = document.documentElement.lang === "ko" ? "‹ 이전" : "‹ Previous";
  next.textContent = document.documentElement.lang === "ko" ? "다음 ›" : "Next ›";
  prev.onclick = () => load(at - 1);
  next.onclick = () => load(at + 1);
  bar.append(prev, close, next);
  close.textContent = document.documentElement.lang === "ko" ? "닫기" : "Close";
  close.onclick = () => box.close();
  box.onclick = (ev) => ev.target === box && box.close();
  box.onclose = () => { box.remove(); all[at].focus(); };
  load(at);
  box.append(frame, bar);
  document.body.append(box);
  box.showModal();
});

// Count which product was opened, and from which of our posts the visitor came (utm_campaign), so that we learn what works.
const from = new URLSearchParams(location.search).get("utm_campaign");
try { if (from) sessionStorage.setItem("from", from.slice(0, 60)); } catch { /* private mode */ }
const count = (path) => {
  let referrer = "";
  try { referrer = sessionStorage.getItem("from") || ""; } catch { /* private mode */ }
  window.goatcounter?.count?.({ path, referrer, event: true });
};
for (const type of ["click", "auxclick"]) document.addEventListener(type, (e) => {
  const a = e.button < 2 && e.target.closest("a.go, a.pic"), box = a && a.host !== location.host && a.closest("li, .record");
  const id = box && (box.dataset.id || box.querySelector('h2 a[href*="s/"], h3 a[href*="s/"]')?.pathname.match(/\/s\/([^/]+)\/$/)?.[1]);
  if (id) count("open-" + id);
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
    const all = await (await fetch(root + "try.json")).json(), url = all[Math.floor(Math.random() * all.length)];
    count("random");
    if (tab) { tab.opener = null; tab.location = url; }
    else location.href = url; // browsers inside other apps refuse a new tab
  } catch { tab?.close(); }
};

// What entered a chart since the last visit. The date never leaves this browser.
const today = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10);
const seen = keep.get(localStorage, "seen") || {};
const last = seen.day === today ? seen.before : seen.day;
if (seen.day !== today) keep.set(localStorage, "seen", { day: today, before: seen.day });
if (last) {
  const rows = document.querySelectorAll(".row"), entered = [...document.querySelectorAll("li[data-in]")].filter((li) => li.dataset.in > last);
  if (entered.length * 2 <= rows.length) for (const li of entered) {
    li.classList.add("fresh");
    li.querySelector("h3").insertAdjacentHTML("beforeend", `<span class="vh"> ${ko ? "지난 방문 뒤 새로 들어옴" : "new since your last visit"}</span>`);
  }
  const news = document.querySelector("[data-news]");
  if (news && news.dataset.news > last && [...news.querySelectorAll("li[data-on]")].every((li) => li.dataset.on > last)) {
    const d = new Date(last + "T00:00:00Z"), opt = { month: ko ? "long" : "short", day: "numeric", timeZone: "UTC" };
    const day = d.toLocaleDateString(ko ? "ko-KR" : "en-GB", opt);
    news.querySelector("[data-changed]").textContent = ko ? `${day}에 본 뒤 바뀐 것` : `Since your visit on ${day}`;
  }
}

// YouTube figures may be shown for 30 days at most, even if this page is never rebuilt.
for (const list of document.querySelectorAll("[data-until]")) if (list.dataset.until < today) list.remove();

const form = document.querySelector("[data-search]");
if (form) {
  const box = form.elements.q, cells = [...document.querySelectorAll(".grid li")].map((li) => [li, li.dataset.k]);
  const show = () => {
    const words = box.value.toLowerCase().split(/\s+/).filter(Boolean);
    const idle = words.join("").length < (/[가-힣]/.test(box.value) ? 1 : 2);
    let n = 0;
    for (const [li, text] of cells) n += !(li.hidden = idle || !words.every((w) => /^[가-힣]$/.test(w) ? (" " + text).includes(" " + w) : text.includes(w)));
    document.querySelector("[data-none]").hidden = idle || n > 0;
    document.querySelector("[data-idle]").hidden = !idle && n > 0; // nothing found: offer the categories
  };
  box.value = new URLSearchParams(location.search).get("q") || "";
  box.oninput = show;
  form.onsubmit = (e) => { e.preventDefault(); show(); };
  show();
  if (matchMedia("(pointer: fine)").matches) box.focus();
}

// The idea wall: one group at a time.
for (const b of document.querySelectorAll("[data-pick]")) b.onclick = () => {
  for (const x of document.querySelectorAll("[data-pick]")) x.setAttribute("aria-pressed", x === b);
  for (const li of document.querySelectorAll(".wall li")) li.hidden = !!b.dataset.pick && li.dataset.g !== b.dataset.pick;
};
