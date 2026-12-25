/* Says which refusals mean that a template is not in the gallery any more. */

const deletedCodes: ReadonlySet<string> = new Set([
  'template_not_found',
  'template_in_recycle_bin',
]);

export function isDeleted(code: string): boolean {
  return deletedCodes.has(code);
}
