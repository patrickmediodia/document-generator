/* Keeps the gallery's list in step with what the page does. */
import {useQueryClient} from '@tanstack/react-query';

import {askListAgain, changeList} from './list-cache';
import type {TemplateSummary} from './template-answers';

export const templateListKey = ['templates'] as const;

/** The list, newest first, with this template in it once. */
function withTemplate(
  templates: TemplateSummary[],
  added: TemplateSummary,
): TemplateSummary[] {
  const others = templates.filter(({id}) => id !== added.id);
  const date = Date.parse(added.uploaded_at);
  const older = others.findIndex(
    ({uploaded_at: uploadedAt}) => Date.parse(uploadedAt) <= date,
  );
  others.splice(older === -1 ? others.length : older, 0, added);
  return others;
}

export interface TemplateCache {
  /** Puts a template in its place by date, unless it is there already. */
  add: (added: TemplateSummary) => void;
  remove: (removedId: string) => void;
  /** Asks for the list again, and keeps the cards until it arrives. */
  refresh: () => void;
}

export function useTemplateCache(): TemplateCache {
  const client = useQueryClient();

  function change(
    update: (templates: TemplateSummary[]) => TemplateSummary[],
  ): void {
    changeList(client, templateListKey, update);
  }

  return {
    add: (added) => change((templates) => withTemplate(templates, added)),
    remove: (removedId) =>
      change((templates) => templates.filter(({id}) => id !== removedId)),
    refresh: () => askListAgain(client, templateListKey),
  };
}
