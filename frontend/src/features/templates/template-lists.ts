/* The gallery's list and the recycle bin's, and how a change shows in them. */
import {queryOptions, useQueryClient} from '@tanstack/react-query';
import type {DataTag} from '@tanstack/react-query';

import {
  listRecycleBinOptions,
  listTemplatesOptions,
} from '@/api/@tanstack/react-query.gen';
import {askAgain} from '@/components/ask-again';

import type {TemplateSummary} from './template-answers';

export const galleryQuery = queryOptions({
  ...listTemplatesOptions(),
  staleTime: 5000,
  select: ({templates}) => templates,
});

export const binQuery = queryOptions({
  ...listRecycleBinOptions(),
  staleTime: 5000,
  select: ({templates}) => templates,
});

function withTemplate(
  templates: TemplateSummary[],
  added: TemplateSummary,
): TemplateSummary[] {
  return [added, ...templates.filter(({id}) => id !== added.id)].sort(
    (first, second) =>
      Date.parse(second.uploaded_at) - Date.parse(first.uploaded_at),
  );
}

export interface TemplateLists {
  addToGallery: (added: TemplateSummary) => void;
  removeFromGallery: (templateId: string) => void;
  /** Takes out a template that no change of the page's has removed. */
  dropFoundGone: (templateId: string) => void;
  removeFromBin: (templateId: string) => void;
  revokeDeletion: (templateId: string) => void;
  refresh: () => void;
}

export function useTemplateLists(): TemplateLists {
  const client = useQueryClient();

  function edit<Listed extends {templates: unknown[]}, Failed>(
    queryKey: DataTag<readonly unknown[], Listed, Failed>,
    change: (templates: Listed['templates']) => Listed['templates'],
  ) {
    // A request from before the change would bring an answer that undoes it.
    void client.cancelQueries({queryKey});
    client.setQueryData(
      queryKey,
      (last) => last && {...last, templates: change(last.templates)},
      // The change is no answer of the server, so the list keeps its age.
      {updatedAt: client.getQueryState(queryKey)?.dataUpdatedAt ?? 0},
    );
  }

  function without(templateId: string) {
    return <Item extends {id: string}>(templates: Item[]) =>
      templates.filter(({id}) => id !== templateId);
  }

  function removeFromGallery(templateId: string) {
    edit(galleryQuery.queryKey, without(templateId));
  }

  return {
    addToGallery: (added) =>
      edit(galleryQuery.queryKey, (templates) =>
        withTemplate(templates, added),
      ),
    removeFromGallery,
    dropFoundGone(templateId) {
      const {queryKey} = galleryQuery;
      const isAsking = client.isFetching({queryKey}) > 0;
      removeFromGallery(templateId);
      // Nothing else would replace the request that has just been ended.
      if (isAsking) {
        askAgain(client, queryKey);
      }
    },
    removeFromBin: (templateId) => edit(binQuery.queryKey, without(templateId)),
    revokeDeletion(templateId) {
      // Keep stale controls off the page even when the refresh fails.
      function deny<Item extends {id: string; may_delete: boolean}>(
        templates: Item[],
      ) {
        return templates.map((item) =>
          item.id === templateId ? {...item, may_delete: false} : item,
        );
      }
      edit(galleryQuery.queryKey, deny);
      edit(binQuery.queryKey, deny);
    },
    refresh() {
      askAgain(client, galleryQuery.queryKey);
      askAgain(client, binQuery.queryKey);
    },
  };
}
