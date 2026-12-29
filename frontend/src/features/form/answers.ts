/* Translates between the form's values and the API's answers. */
import type {FormField} from './form-template';

/** Null means part of a date. */
export type Value = string | boolean | null;
export type FormValues = Record<string, Value>;
export type Answers = Readonly<Record<string, string | boolean>>;

export function startValues(fields: readonly FormField[]): FormValues {
  return Object.fromEntries(fields.map(({name, start}) => [name, start]));
}

export function hasAnswers(
  fields: readonly FormField[],
  values: FormValues,
): boolean {
  return fields.some(({name, start}) => values[name] !== start);
}

/** isDirty can still be waiting for validation when the person leaves. */
export function isUnsaved(
  fields: readonly FormField[],
  values: FormValues,
  downloaded: Partial<FormValues> | undefined,
): boolean {
  return (
    hasAnswers(fields, values) &&
    fields.some(({name}) => values[name] !== downloaded?.[name])
  );
}

/** Omit only what was empty or unticked and still is. */
export function answersToSend(
  fields: readonly FormField[],
  values: FormValues,
): Answers {
  const entries: [string, string | boolean][] = [];
  for (const {id, name, start} of fields) {
    const value = values[name];
    if (
      value != null &&
      (value !== start || (value !== '' && value !== false))
    ) {
      entries.push([id, value]);
    }
  }
  return Object.fromEntries(entries);
}
