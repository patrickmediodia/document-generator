/*
 * The short form of a file's hash, for telling templates apart at a glance. Only
 * the whole hash says that two files are the same.
 */
export function shortFingerprint(sha256: string): string {
  return sha256.slice(0, 8);
}
