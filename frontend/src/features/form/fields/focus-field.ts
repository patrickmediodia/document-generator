/* Moves focus to the control of a field. */

export function focusField(fieldId: string): void {
  const field = [
    ...document.querySelectorAll<HTMLElement>('[data-field-id]'),
  ].find((element) => element.dataset.fieldId === fieldId);
  field?.querySelector<HTMLElement>('textarea, input, button')?.focus();
}
