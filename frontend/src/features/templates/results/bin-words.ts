/* The words about a template that was moved to or from the recycle bin. */
import {isolated} from '@/lib/isolate-name';
import {backWords, deletedForGoodWords} from '@/lib/restore-words';

import type {ResultMessage} from './result-message';

const binKinds = [
  'binned',
  'restored',
  'purged',
  'removedForGood',
  'leftBin',
  'actionFailed',
] as const;

interface Words {
  title: string;
  text?: string;
}

/** What became of a template that was moved to or from the recycle bin. */
export type BinResult = Extract<
  ResultMessage,
  {kind: (typeof binKinds)[number]}
>;

export function binWords(result: BinResult): Words {
  switch (result.kind) {
    case 'binned':
      return {
        title: `"${isolated(result.template.name)}" is in the recycle bin.`,
        text: 'You can restore it for 30 days.',
      };
    case 'restored':
      return backWords(result.oldName, result.name);
    case 'purged':
      return deletedForGoodWords(result.name);
    case 'removedForGood':
      return {title: `"${isolated(result.name)}" was deleted for good.`};
    case 'leftBin':
      return {
        title: `"${isolated(result.name)}" is no longer in the recycle bin.`,
        text: 'The list is up to date now.',
      };
    case 'actionFailed':
      break;
  }
  return {title: result.title, text: result.reason};
}

export function isBinResult(result: ResultMessage): result is BinResult {
  const kinds: readonly string[] = binKinds;
  return kinds.includes(result.kind);
}
