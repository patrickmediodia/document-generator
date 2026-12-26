/* How the page writes the size of files. */
const units = ['KB', 'MB', 'GB'] as const;

export function formatSize(bytes: number): string {
  let size = bytes / 1024;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  const digits = new Intl.NumberFormat('en', {maximumFractionDigits: 1});
  return `${digits.format(size)} ${units[unit] ?? 'GB'}`;
}
