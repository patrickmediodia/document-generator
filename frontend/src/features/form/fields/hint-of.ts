/* The small print under a field. */
import type {FormField} from '../form-template';
import {startOf} from '../answers';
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
      'Ticked in only some places in the template. Your answer applies to all',
    typeof value === 'string' &&
      isOtherText(field, value) &&
      // The template's own text was typed by nobody.
      `Not in the list. It will be used as ${value === startOf(field) ? 'it is' : 'typed'}`,
  ].filter((note) => note !== false);
  return notes.length > 0 ? notes.join('. ') : undefined;
}
