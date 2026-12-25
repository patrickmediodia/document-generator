/* Names the link of a template's card, so that focus can return to it. */
export function cardLinkId(templateId: string): string {
  return `template-link-${templateId}`;
}
