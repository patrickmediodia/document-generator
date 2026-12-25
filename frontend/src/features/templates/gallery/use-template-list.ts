import {useEffect, useEffectEvent, useRef, useState} from 'react';
import type {RefObject} from 'react';

import type {ApiResult} from '@/lib/request-api';

import type {TemplateSummary} from '../template-answers';
import {listTemplates} from '../templates-api';
import {useRefreshOnReturn} from './use-refresh-on-return';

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

const none: TemplateSummary[] = [];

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
  reload: () => void;
  /** Puts a template in its place by date, unless it is there already. */
  add: (added: TemplateSummary) => void;
  remove: (removedId: string) => void;
}

interface TemplateListOptions {
  /** Takes focus if a card that had it has gone when the tab is shown. */
  headingRef: RefObject<HTMLHeadingElement | null>;
  /** A new number asks for the list again, and shows the old one meanwhile. */
  visit: number;
  /** A visit's first list arrived, or a retry's, or why it did not. */
  onLoaded: () => void;
  /** A template is no longer in the library. */
  onRemoved: (templateId: string) => void;
}

/** Loads the templates, and keeps the list in step with what the page does. */
export function useTemplateList({
  visit,
  headingRef,
  onLoaded,
  onRemoved,
}: TemplateListOptions): TemplateListControl {
  const [list, setList] = useState<TemplateList>({status: 'loading'});
  const [attempt, setAttempt] = useState(0);
  const isAskingRef = useRef(false);
  /** The visit whose list has arrived. A later list moves nothing. */
  const answeredRef = useRef<number>(null);

  const loaded = useEffectEvent(onLoaded);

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
            ? current
            : next,
        );
        if (answeredRef.current !== visit) {
          answeredRef.current = visit;
          loaded();
        }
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

  const shown = list.status === 'ready' ? list.templates : none;
  useRefreshOnReturn(refresh, shown, headingRef);

  return {
    list,
    templates: shown,
    reload() {
      setList({status: 'loading'});
      answeredRef.current = null;
      refresh();
    },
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
