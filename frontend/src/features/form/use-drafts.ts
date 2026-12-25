/* Keeps every form's answers in memory while the page is open. */
import {useMemo, useState} from 'react';

import {emptyDraft, isUnfinished, withAnswer} from './answers';
import type {Answers, Draft} from './answers';
import type {FormField} from './form-template';

export interface DraftActions {
  answer: (
    templateId: string,
    field: FormField,
    value: string | boolean,
  ) => void;
  clear: (templateId: string) => void;
  markDownloaded: (templateId: string, answers: Answers) => void;
  discard: (templateId: string) => void;
}

interface Drafts {
  draftOf: (templateId: string) => Draft;
  /** The templates with answers that have not been downloaded. */
  unfinished: ReadonlySet<string>;
  /** The same functions for as long as the page is open. */
  actions: DraftActions;
}

export function useDrafts(): Drafts {
  const [drafts, setDrafts] = useState<ReadonlyMap<string, Draft>>(
    () => new Map(),
  );

  const actions = useMemo(() => {
    function change(templateId: string, edit: (draft: Draft) => Draft) {
      setDrafts((current) =>
        new Map(current).set(
          templateId,
          edit(current.get(templateId) ?? emptyDraft),
        ),
      );
    }

    return {
      answer(templateId: string, field: FormField, value: string | boolean) {
        change(templateId, (draft) => ({
          ...draft,
          answers: withAnswer(draft.answers, field, value),
        }));
      },
      clear(templateId: string) {
        change(templateId, () => emptyDraft);
      },
      markDownloaded(templateId: string, downloaded: Answers) {
        change(templateId, (draft) => ({...draft, downloaded}));
      },
      discard(templateId: string) {
        setDrafts((current) => {
          const others = new Map(current);
          others.delete(templateId);
          return others;
        });
      },
    };
  }, []);

  // The same set until its content changes, so that typing does not draw the
  // gallery again.
  const unfinishedIds = [...drafts]
    .filter(([, draft]) => isUnfinished(draft))
    .map(([id]) => id)
    .join();
  const unfinished = useMemo(
    () => new Set(unfinishedIds.split(',').filter(Boolean)),
    [unfinishedIds],
  );

  return {
    draftOf: (templateId) => drafts.get(templateId) ?? emptyDraft,
    unfinished,
    actions,
  };
}
