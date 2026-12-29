/* Finds what is wrong with a form's answers, and what is left blank. */
import type {FormValues, Value} from './answers';
import type {FormField} from './form-template';

const longestAnswer = 10_000;
// An earlier date is a year typed with too few digits: "26" is taken as 0026.
const earliestDate = '1000-01-01';

/** What is wrong with a field's answer, if anything is. */
export function problemOf(field: FormField, answer: Value): string | undefined {
  if (answer === field.start) {
    return undefined;
  }
  if (answer === null) {
    return 'Enter a real date, or clear it';
  }
  if (typeof answer !== 'string') {
    return undefined;
  }
  if (field.type === 'date' && answer !== '' && answer < earliestDate) {
    return 'Enter the year with four digits';
  }
  // Counted as the API counts, so that no character counts twice.
  return Array.from(answer).length > longestAnswer
    ? 'Use 10,000 characters or fewer'
    : undefined;
}

/**
 * The fields that would be empty in the document. A checkbox is never blank,
 * because unticked is an answer.
 */
export function blankFields(
  fields: readonly FormField[],
  values: FormValues,
): FormField[] {
  return fields.filter(
    (field) =>
      field.type !== 'checkbox' &&
      String(values[field.name] ?? '').trim() === '',
  );
}
