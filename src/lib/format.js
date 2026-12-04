export const ACTIVE = ["running", "stopping", "finishing"];
export const STATUSES = ["Pending", "Confirmed", "Dismissed"];
export const timecode = (value = 0, fraction = false) => {
  if (!Number.isFinite(value)) return "—";
  const h = Math.floor(value / 3600),
    m = Math.floor(value / 60) % 60,
    s = Math.floor(value) % 60;
  const main = [h, m, s].map((part) => String(part).padStart(2, "0")).join(":");
  return fraction
    ? `${main}.${String(Math.floor((value % 1) * 100 + 1e-6)).padStart(2, "0")}`
    : main;
};
export const bytes = (n = 0) => `${(n / 1024 / 1024).toFixed(1)} MB`;
export const humanStatus = (status) =>
  ({
    ready: "Ready to analyze",
    running: "Analyzing video",
    finishing: "Preparing playback",
    stopping: "Stopping analysis",
    completed: "Analysis complete",
    cancelled: "Analysis stopped",
    failed: "Analysis incomplete",
    interrupted: "Analysis interrupted",
  })[status] || "No video selected";
export function parseTime(value) {
  if (!value.trim()) return null;
  const parts = value.split(":");
  if (parts.length > 3 || parts.some((p) => !/^\d+(\.\d+)?$/.test(p)))
    return NaN;
  return parts.reduce((sum, part) => sum * 60 + Number(part), 0);
}
