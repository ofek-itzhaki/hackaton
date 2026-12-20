/** "just now", "18 min ago", "2 h ago", then a date. */
export function ago(iso: string, now = Date.now()) {
  const at = new Date(iso);
  const minutes = Math.floor((now - at.getTime()) / 60_000);
  if (minutes >= 0 && minutes < 1) return "just now";
  if (minutes >= 0 && minutes < 60) return minutes + " min ago";
  if (minutes >= 0 && minutes < 1440)
    return Math.floor(minutes / 60) + " h ago";
  return at.toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}
