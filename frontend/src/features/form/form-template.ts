/* What the form knows of a template, read from the API's answer. */
import type {components} from '@/api-types';
import {isCount, isRecord, readEach} from '@/lib/read-json';

type ApiField = components['schemas']['TemplateField'];

interface FieldBase {
  id: string;
  label: string;
  /** How many places in the document the answer fills. */
  occurrences: number;
}

interface CheckboxField extends FieldBase {
  type: 'checkbox';
  /** Whether the template has the box ticked. */
  checked: boolean;
  /** Whether the template ticks only some of its places. */
  differs: boolean;
}

interface ValuedBase extends FieldBase {
  /**
   * What the template already holds, or empty. It comes from an uploaded file,
   * so it is only ever shown as text in a control.
   */
  start: string;
}

interface TypedField extends ValuedBase {
  type: Exclude<ApiField['type'], 'checkbox' | 'choice'>;
}

interface ChoiceField extends ValuedBase {
  type: 'choice';
  /** Whether other text than an option is accepted. */
  allowsOther: boolean;
  /** The labels, which are also what the API takes as answers. */
  options: string[];
}

export type FormField = TypedField | CheckboxField | ChoiceField;

export interface FormTemplate {
  name: string;
  /** In the order that the form shows them. */
  fields: FormField[];
}

function readOption(value: unknown): string | undefined {
  return isRecord(value) && typeof value.label === 'string'
    ? value.label
    : undefined;
}

function readValuedBase(
  base: FieldBase,
  {start}: Record<string, unknown>,
): ValuedBase | undefined {
  return typeof start === 'string' ? {...base, start} : undefined;
}

function readChoice(
  base: ValuedBase,
  value: Record<string, unknown>,
): ChoiceField | undefined {
  const options = readEach(value.options, readOption);
  const {allows_other: allowsOther} = value;
  return options && typeof allowsOther === 'boolean'
    ? {...base, type: 'choice', allowsOther, options}
    : undefined;
}

function readCheckbox(
  base: FieldBase,
  {checked, differs}: Record<string, unknown>,
): CheckboxField | undefined {
  return typeof checked === 'boolean' && typeof differs === 'boolean'
    ? {...base, type: 'checkbox', checked, differs}
    : undefined;
}

function readBase(value: Record<string, unknown>): FieldBase | undefined {
  const {id, label, occurrences} = value;
  return typeof id === 'string' &&
    typeof label === 'string' &&
    isCount(occurrences)
    ? {id, label, occurrences}
    : undefined;
}

/** A field that starts with text: all but a checkbox. */
function readValued(
  base: ValuedBase,
  value: Record<string, unknown>,
): FormField | undefined {
  const {type} = value;
  if (type === 'choice') {
    return readChoice(base, value);
  }
  return type === 'text' || type === 'date' ? {...base, type} : undefined;
}

function readField(value: unknown): FormField | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  const base = readBase(value);
  if (!base) {
    return undefined;
  }
  if (value.type === 'checkbox') {
    return readCheckbox(base, value);
  }
  const valued = readValuedBase(base, value);
  return valued && readValued(valued, value);
}

export async function readFormTemplate(
  response: Response,
): Promise<FormTemplate | undefined> {
  const body: unknown = await response.json();
  if (!isRecord(body) || typeof body.name !== 'string') {
    return undefined;
  }
  const fields = readEach(body.fields, readField);
  return fields && {name: body.name, fields};
}
