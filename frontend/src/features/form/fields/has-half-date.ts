/*
 * Asks the date boxes themselves, which know of a part of a date before the page
 * has been told of it.
 */
import type {RefObject} from 'react';

export function hasHalfDate(
  formRef: RefObject<HTMLFormElement | null>,
): boolean {
  return [...(formRef.current?.elements ?? [])].some(
    (element) =>
      element instanceof HTMLInputElement && element.validity.badInput,
  );
}
