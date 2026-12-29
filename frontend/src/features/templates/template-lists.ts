/* The gallery's list and the recycle bin's, and how a change shows in them. */
import {queryOptions, useQueryClient} from '@tanstack/react-query';
import type {QueryKey} from '@tanstack/react-query';

import {
  listRecycleBinOptions,
  listTemplatesOptions,
} from '@/api/@tanstack/react-query.gen';
import {askAgain} from '@/components/ask-again';

import type {TemplateSummary} from './template-answers';

export const galleryQuery = queryOptions({
  ...listTemplatesOptions(),
  select: ({templates}) => templates,
});

export const binQuery = queryOptions({
  ...listRecycleBinOptions(),
  select: ({templates}) => templates,
});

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

export interface TemplateLists {
  /** Shows a template in the gallery at once, in its place by date. */
  addToGallery: (added: TemplateSummary) => void;
  /** Takes a template out of the gallery at once. */
  removeFromGallery: (templateId: string) => void;
  /** Takes out a template that no change of the page's has removed. */
  forgetFromGallery: (templateId: string) => void;
  /** Takes a template out of the recycle bin at once. */
  removeFromBin: (templateId: string) => void;
  /** Asks for both lists again, and keeps what they show until then. */
  refresh: () => void;
}

export function useTemplateLists(): TemplateLists {
  const client = useQueryClient();

  /** Ends a request from before the change, whose answer would undo it. */
  function settle(queryKey: QueryKey) {
    void client.cancelQueries({queryKey});
    // The change is no answer of the server, so the list keeps its age.
    const updatedAt = client.getQueryState(queryKey)?.dataUpdatedAt;
    return updatedAt === undefined ? {} : {updatedAt};
  }

  function changeGallery(
    change: (templates: TemplateSummary[]) => TemplateSummary[],
  ) {
    const {queryKey} = galleryQuery;
    const options = settle(queryKey);
    client.setQueryData(
      queryKey,
      (last) => last && {...last, templates: change(last.templates)},
      options,
    );
  }

  function removeFromGallery(templateId: string) {
    changeGallery((templates) => templates.filter(({id}) => id !== templateId));
  }

  return {
    addToGallery: (added) =>
      changeGallery((templates) => withTemplate(templates, added)),
    removeFromGallery,
    forgetFromGallery(templateId) {
      const {queryKey} = galleryQuery;
      const isAsking = client.isFetching({queryKey}) > 0;
      removeFromGallery(templateId);
      // Nothing else would replace the request that has just been ended.
      if (isAsking) {
        askAgain(client, queryKey);
      }
    },
    removeFromBin(templateId) {
      const {queryKey} = binQuery;
      const options = settle(queryKey);
      client.setQueryData(
        queryKey,
        (last) =>
          last && {
            ...last,
            templates: last.templates.filter(({id}) => id !== templateId),
          },
        options,
      );
    },
    refresh() {
      askAgain(client, galleryQuery.queryKey);
      askAgain(client, binQuery.queryKey);
    },
  };
}
