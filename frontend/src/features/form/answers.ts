/* What the person has put in a form. */
import type {FormField} from './form-template';

/**
 * What differs from how the form starts, by field ID, as the API takes it. A
 * field that is as the template has it has no entry.
 */
export type Answers = Readonly<Record<string, string | boolean>>;

/** A form's answers, and those that were last downloaded. */
export interface Draft {
  answers: Answers;
  downloaded: Answers | undefined;
}

export const emptyDraft: Draft = {answers: {}, downloaded: undefined};

export function hasAnswers(answers: Answers): boolean {
  return Object.keys(answers).length > 0;
}

export function areSame(answers: Answers, others: Answers): boolean {
  const ids = Object.keys(answers);
  return (
    ids.length === Object.keys(others).length &&
    ids.every((id) => answers[id] === others[id])
  );
}

/**
 * Whether answers have changed since the form opened and no downloaded document
 * holds them.
 */
export function isUnsaved({answers, downloaded}: Draft): boolean {
  return (
    hasAnswers(answers) &&
    !(downloaded !== undefined && areSame(answers, downloaded))
  );
}

/** How a field starts: as the template has it. */
export function startOf(field: FormField): string | boolean {
  return field.type === 'checkbox' ? field.checked : field.start;
}

/** The answers with this one in them. */
export function withAnswer(
  answers: Answers,
  field: FormField,
  value: string | boolean,
): Answers {
  const others = Object.entries(answers).filter(([id]) => id !== field.id);
  const isAsStarted = value === startOf(field);
  return Object.fromEntries(
    isAsStarted ? others : [...others, [field.id, value]],
  );
}

/**
 * What the API is sent. It leaves a field without an answer empty or unticked,
 * so the template's own values go too.
 */
export function answersToSend(
  fields: readonly FormField[],
  answers: Answers,
): Answers {
  const starts = fields
    .map((field) => [field.id, startOf(field)] as const)
    .filter(([, start]) => start !== '' && start !== false);
  return {...Object.fromEntries(starts), ...answers};
}
