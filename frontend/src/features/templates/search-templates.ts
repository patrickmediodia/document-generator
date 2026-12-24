import type {TemplateSummary} from './template-answers';

/** Ignores case and whether an accent is part of its letter. */
function comparable(text: string) {
  return text.normalize('NFC').toLowerCase();
}

export function searchTemplates(
  templates: TemplateSummary[],
  search: string,
): TemplateSummary[] {
  const wanted = comparable(search.trim());
  return templates.filter(({name}) => comparable(name).includes(wanted));
}

export function countTemplates(
  shown: number,
  total: number,
  search: string,
): string {
  const noun = total === 1 ? 'template' : 'templates';
  return search.trim() === ''
    ? `${total} ${noun}`
    : `${shown} of ${total} ${noun}`;
}
