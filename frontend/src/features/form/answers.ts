/* What the person has put in a form. */

/**
 * The answers by field ID, as the API takes them. A field with nothing in it
 * has no entry, and neither has an unticked checkbox.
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

function areSame(answers: Answers, others: Answers): boolean {
  const ids = Object.keys(answers);
  return (
    ids.length === Object.keys(others).length &&
    ids.every((id) => answers[id] === others[id])
  );
}

/** Whether there are answers that no downloaded document holds. */
export function isUnfinished({answers, downloaded}: Draft): boolean {
  return (
    hasAnswers(answers) &&
    !(downloaded !== undefined && areSame(answers, downloaded))
  );
}

/** The answers with this one in them. An empty one leaves no entry. */
export function withAnswer(
  answers: Answers,
  fieldId: string,
  value: string | boolean,
): Answers {
  const others = Object.entries(answers).filter(([id]) => id !== fieldId);
  const isEmpty = value === '' || value === false;
  return Object.fromEntries(isEmpty ? others : [...others, [fieldId, value]]);
}
