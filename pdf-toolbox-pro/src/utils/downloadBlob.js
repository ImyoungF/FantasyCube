export function downloadBlob(blob, filename, response) {
  // Auto-detect filename from Content-Disposition header if available
  if (response) {
    const disposition = response.headers.get("Content-Disposition") || "";
    const match = disposition.match(/filename[^;=\n]*=((["\u0027]).*?\2|[^;\n]*)/);
    if (match) {
      filename = (match[1] || "").replace(/["\u0027]/g, "");
    }
    // Auto-detect extension from Content-Type for zip files
    const contentType = response.headers.get("Content-Type") || "";
    if (contentType.includes("zip") && !filename.endsWith(".zip")) {
      filename = filename.replace(/\.[^.]+$/, "") + ".zip";
    }
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
