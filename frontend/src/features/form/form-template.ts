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
}

interface ChoiceField extends FieldBase {
  type: 'choice';
  /** Whether other text than an option is accepted. */
  allowsOther: boolean;
  /** The labels, which are also what the API takes as answers. */
  options: string[];
}

export type FormField =
  | (FieldBase & {type: Exclude<ApiField['type'], 'checkbox' | 'choice'>})
  | CheckboxField
  | ChoiceField;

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

function readChoice(
  base: FieldBase,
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
  {checked}: Record<string, unknown>,
): CheckboxField | undefined {
  return typeof checked === 'boolean'
    ? {...base, type: 'checkbox', checked}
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

function readField(value: unknown): FormField | undefined {
  if (!isRecord(value)) {
    return undefined;
  }
  const base = readBase(value);
  const {type} = value;
  if (!base) {
    return undefined;
  }
  if (type === 'choice') {
    return readChoice(base, value);
  }
  if (type === 'checkbox') {
    return readCheckbox(base, value);
  }
  return type === 'text' || type === 'date' ? {...base, type} : undefined;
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
