/* The small print under a field. */
import type {FormField} from '../form-template';
import {listSpelling} from './list-spelling';

/** Text of one's own in a list that takes it, which no option matches. */
function isOtherText(field: FormField, answer: string): boolean {
  return (
    field.type === 'choice' &&
    field.allowsOther &&
    answer.trim() !== '' &&
    listSpelling(field.options, answer) === undefined
  );
}

/** The small print for what a field shows. */
export function hintOf(
  field: FormField,
  value: string | boolean,
): string | undefined {
  const notes = [
    field.occurrences > 1 && `Used in ${field.occurrences} places`,
    field.type === 'checkbox' &&
      field.differs &&
      'Ticked in some places in the template',
    typeof value === 'string' &&
      isOtherText(field, value) &&
      'Not in the list. It will be used as typed',
  ].filter((note) => note !== false);
  return notes.length > 0 ? notes.join('. ') : undefined;
}
