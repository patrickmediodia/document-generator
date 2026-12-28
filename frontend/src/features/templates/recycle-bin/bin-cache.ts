/* Keeps the recycle bin's list in step with what its page does. */
import {useQueryClient} from '@tanstack/react-query';

import {askListAgain, changeList} from '../list-cache';
import type {DeletedTemplate} from './bin-api';

export const binKey = ['recycle-bin'] as const;

interface BinCache {
  remove: (removedId: string) => void;
  /** Asks for the list again, and keeps the rows until it arrives. */
  refresh: () => void;
}

export function useBinCache(): BinCache {
  const client = useQueryClient();
  return {
    remove: (removedId) =>
      changeList<DeletedTemplate>(client, binKey, (rows) =>
        rows.filter(({id}) => id !== removedId),
      ),
    refresh: () => askListAgain(client, binKey),
  };
}
