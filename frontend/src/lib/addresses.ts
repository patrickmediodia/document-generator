/* Checks the ID in a template address before asking the API. */
/** Whether the text can be a template's ID at all. */
export function isTemplateId(id: string): boolean {
  return /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/iu.test(id);
}
