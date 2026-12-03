// Run this in the browser console while the OLD AWS AIF・MLA HTML page is open.
// It exports only the legacy study data keys used by that page. It does not send data anywhere.
(() => {
  const keys = ["aws_wrong", "aws_memos", "aws_hist", "aws_intHist"];
  const data = { format: "aws-study-legacy-backup", version: 1, exportedAt: new Date().toISOString() };
  for (const key of keys) {
    const raw = localStorage.getItem(key);
    if (raw !== null) {
      try { data[key] = JSON.parse(raw); } catch { data[key] = raw; }
    }
  }
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "aws-study-legacy-browser-data.json";
  a.click();
  URL.revokeObjectURL(a.href);
  console.info("Exported keys:", keys.filter(k => Object.hasOwn(data, k)));
})();
