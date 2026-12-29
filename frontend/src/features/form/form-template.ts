/* Turns the API's checked template into what the form knows of it. */
import type {Template, TemplateField} from '@/api/types.gen';

interface FieldBase {
  id: string;
  /** A simple form name, since Word IDs can look like nested paths. */
  name: string;
  label: string;
  /** How many places in the document the answer fills. */
  occurrences: number;
}

interface CheckboxField extends FieldBase {
  type: 'checkbox';
  /** Whether the template has the box ticked. */
  start: boolean;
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
  type: Exclude<TemplateField['type'], 'checkbox' | 'choice'>;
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

function toFormField(field: TemplateField, index: number): FormField {
  const {id, label, occurrences} = field;
  const base = {id, label, occurrences, name: `f${index}`};
  if (field.type === 'checkbox') {
    const {type, checked, differs} = field;
    return {...base, type, start: checked, differs};
  }
  const {type, start} = field;
  if (type !== 'choice') {
    return {...base, type, start};
  }
  const {allows_other: allowsOther, options} = field;
  const labels = options.map((option) => option.label);
  return {...base, type, start, allowsOther, options: labels};
}

export function readFormTemplate({name, fields}: Template): FormTemplate {
  return {name, fields: fields.map(toFormField)};
}
