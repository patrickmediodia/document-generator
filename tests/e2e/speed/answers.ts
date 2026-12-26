/* Made-up answers of the API, of any size. */
import type {components} from '../../../frontend/src/api-types.ts';

type Schemas = components['schemas'];
type Field = Schemas['TemplateField'];

const kinds = ['Lease', 'Offer', 'Invoice', 'Notice', 'Renewal'];

export function templateId(number: number): string {
  return `00000000-0000-4000-8000-${String(number).padStart(12, '0')}`;
}

export function templatesOf(count: number): Schemas['TemplateSummary'][] {
  return Array.from({length: count}, (_, number) => ({
    id: templateId(number),
    name: `${kinds[number % kinds.length] ?? ''} agreement ${number}`,
    uploaded_at: '2026-12-25T01:00:00Z',
    sha256: number.toString(16).padStart(64, '0'),
    field_count: 20,
  }));
}

/** Fields of every kind, in turn. */
export function fieldsOf(count: number): Field[] {
  return Array.from({length: count}, (_, number): Field => {
    const base = {
      id: `name:${number}`,
      label: `Field ${number}`,
      occurrences: 1,
    };
    switch (number % 4) {
      case 0:
        return {...base, type: 'text', start: ''};
      case 1:
        return {...base, type: 'date', date_format: null, start: ''};
      case 2:
        return {
          ...base,
          type: 'choice',
          allows_other: false,
          options: [
            {label: 'Leeds', value: '1'},
            {label: 'Taguig', value: '2'},
          ],
          start: '',
        };
      default:
        return {...base, type: 'checkbox', checked: false, differs: false};
    }
  });
}
