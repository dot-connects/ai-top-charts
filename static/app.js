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
