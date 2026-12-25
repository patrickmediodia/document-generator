/* Finds what is wrong with a form's answers, and what is left blank. */
import type {Answers} from './answers';
import type {FormField} from './form-template';

const longestAnswer = 10_000;

/** What is wrong with a field's answer, if anything is. */
export function problemOf(
  answer: string | boolean | undefined,
  isUnfinishedDate: boolean,
): string | undefined {
  if (isUnfinishedDate) {
    return 'Enter a complete date, or clear it';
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
    ({id, type}) =>
      type !== 'checkbox' && String(answers[id] ?? '').trim() === '',
  );
}
