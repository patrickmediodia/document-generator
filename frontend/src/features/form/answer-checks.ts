/* Finds what is wrong with a form's answers, and what is left blank. */
import {startOf} from './answers';
import type {Answers} from './answers';
import type {FormField} from './form-template';

const longestAnswer = 10_000;
// An earlier date is a year typed with too few digits: "26" is taken as 0026.
const earliestDate = '1000-01-01';

/** What is wrong with a field's answer, if anything is. */
export function problemOf(
  type: FormField['type'],
  answer: string | boolean | undefined,
  isUnfinishedDate: boolean,
): string | undefined {
  if (isUnfinishedDate) {
    return 'Enter a real date, or clear it';
  }
  const isTooEarly =
    type === 'date' &&
    typeof answer === 'string' &&
    answer !== '' &&
    answer < earliestDate;
  if (isTooEarly) {
    return 'Enter the year with four digits';
  }
  // Counted as the API counts, so that no character counts twice.
  return typeof answer === 'string' && Array.from(answer).length > longestAnswer
    ? 'Use 10,000 characters or fewer'
    : undefined;
}

/**
 * The fields that would be empty in the document. A checkbox is never blank,
 * because unticked is an answer.
 */
export function blankFields(
  fields: readonly FormField[],
  answers: Answers,
): FormField[] {
  return fields.filter(
    (field) =>
      field.type !== 'checkbox' &&
      String(answers[field.id] ?? startOf(field)).trim() === '',
  );
}
