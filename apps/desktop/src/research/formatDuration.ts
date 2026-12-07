export function formatDuration(value: [number, number] | number | null | undefined): string {
  if (value === null || value === undefined) return "Unavailable";
  const milliseconds = typeof value === "number" ? value : value[0] / value[1];
  if (milliseconds < 1000) return `${milliseconds.toLocaleString()} ms`;
  const seconds = milliseconds / 1000;
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor(seconds % 86400 / 3600);
  const minutes = Math.floor(seconds % 3600 / 60);
  const remainder = seconds % 60;
  return [days && `${days}d`, hours && `${hours}h`, minutes && `${minutes}m`,
    remainder && `${remainder.toLocaleString()}s`].filter(Boolean).join(" ");
}
