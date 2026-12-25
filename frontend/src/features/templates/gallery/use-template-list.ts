/* Loads the templates, and keeps the list in step with what the page does. */
import {useEffect, useRef, useState} from 'react';

import type {ApiResult} from '@/lib/request-api';

import type {TemplateSummary} from '../template-answers';
import {listTemplates} from '../templates-api';

export type TemplateList =
  | {status: 'loading'}
  /** The reason is the API's own, if it gave one. */
  | {status: 'failed'; reason: string | undefined}
  | {status: 'ready'; templates: TemplateSummary[]};

function toList(result: ApiResult<TemplateSummary[]>): TemplateList {
  if (result.kind === 'ok') {
    return {status: 'ready', templates: result.data};
  }
  const reason = result.kind === 'refused' ? result.message : undefined;
  return {status: 'failed', reason};
}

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

interface TemplateListControl {
  list: TemplateList;
  /** Empty until the list is loaded. */
  templates: TemplateSummary[];
  /** The visit whose list last arrived, or failed to. */
  loadedVisit: number | undefined;
  reload: () => void;
  /** Asks for the list again, and keeps the cards until it arrives. */
  refresh: () => void;
  /** Puts a template in its place by date, unless it is there already. */
  add: (added: TemplateSummary) => void;
  remove: (removedId: string) => void;
}

interface TemplateListOptions {
  /** A new number asks for the list again, and shows the old one meanwhile. */
  visit: number;
  /** A template is no longer in the library. */
  onRemoved: (templateId: string) => void;
}

export function useTemplateList({
  visit,
  onRemoved,
}: TemplateListOptions): TemplateListControl {
  const [list, setList] = useState<TemplateList>({status: 'loading'});
  const [attempt, setAttempt] = useState(0);
  const isAskingRef = useRef(false);
  const [loadedVisit, setLoadedVisit] = useState<number>();

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      isAskingRef.current = true;
      const result = await listTemplates(controller.signal);
      if (result.kind !== 'cancelled') {
        isAskingRef.current = false;
        const next = toList(result);
        // Cards on screen are worth more than the news that asking failed.
        setList((current) =>
          current.status === 'ready' && next.status === 'failed'
            ? // A copy, so that the answer counts as one.
              {...current}
            : next,
        );
        setLoadedVisit(visit);
      }
    }

    void load();
    return () => controller.abort();
  }, [attempt, visit]);

  function changeTemplates(
    change: (templates: TemplateSummary[]) => TemplateSummary[],
  ) {
    setList((current) =>
      current.status === 'ready'
        ? {status: 'ready', templates: change(current.templates)}
        : current,
    );
  }

  function refresh() {
    setAttempt((count) => count + 1);
  }

  return {
    list,
    templates: list.status === 'ready' ? list.templates : [],
    loadedVisit,
    reload() {
      setList({status: 'loading'});
      // The answer to a retry counts as the visit's list anew.
      setLoadedVisit(undefined);
      refresh();
    },
    refresh,
    add(added: TemplateSummary) {
      changeTemplates((templates) => withTemplate(templates, added));
      // A list asked for before the file was stored would drop it again.
      if (isAskingRef.current) {
        refresh();
      }
    },
    remove(removedId: string) {
      changeTemplates((templates) =>
        templates.filter(({id}) => id !== removedId),
      );
      // A list asked for before the deletion would bring it back.
      if (isAskingRef.current) {
        refresh();
      }
      onRemoved(removedId);
    },
  };
}
