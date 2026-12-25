import {useEffect, useState} from 'react';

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

interface TemplateListControl {
  list: TemplateList;
  /** Empty until the list is loaded. */
  templates: TemplateSummary[];
  reload: () => void;
  /** Puts a new template at the top of the list. */
  addFirst: (added: TemplateSummary) => void;
  remove: (removedId: string) => void;
}

/** Loads the templates, and keeps the list in step with what the page does. */
export function useTemplateList(): TemplateListControl {
  const [list, setList] = useState<TemplateList>({status: 'loading'});
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      const result = await listTemplates(controller.signal);
      if (result.kind !== 'cancelled') {
        setList(toList(result));
      }
    }

    void load();
    return () => controller.abort();
  }, [attempt]);

  function changeTemplates(
    change: (templates: TemplateSummary[]) => TemplateSummary[],
  ) {
    setList((current) =>
      current.status === 'ready'
        ? {status: 'ready', templates: change(current.templates)}
        : current,
    );
  }

  return {
    list,
    templates: list.status === 'ready' ? list.templates : [],
    reload() {
      setList({status: 'loading'});
      setAttempt((count) => count + 1);
    },
    addFirst(added: TemplateSummary) {
      changeTemplates((templates) => [
        added,
        ...templates.filter(({id}) => id !== added.id),
      ]);
    },
    remove(removedId: string) {
      changeTemplates((templates) =>
        templates.filter(({id}) => id !== removedId),
      );
    },
  };
}
