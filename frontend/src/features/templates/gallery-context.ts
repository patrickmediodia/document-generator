/* Shares the search and the last result between visits to the gallery. */
import {createContext, use} from 'react';

import type {useResult} from './results/use-result';

interface Session {
  search: string;
  setSearch: (value: string) => void;
  messages: ReturnType<typeof useResult>;
  fromBin: boolean;
}

export const GalleryContext = createContext<Session | undefined>(undefined);

export function useGallerySession(): Session {
  const session = use(GalleryContext);
  if (!session) {
    throw new Error('The gallery needs a GallerySession around it.');
  }
  return session;
}
