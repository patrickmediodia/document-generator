/* Shares the layout, search and last result between visits to the gallery. */
import {createContext, use} from 'react';

import type {useGalleryMessages} from './messages/use-gallery-messages';

export type View = 'Gallery' | 'Table';

interface Session {
  view: View;
  setView: (view: View) => void;
  search: string;
  setSearch: (value: string) => void;
  messages: ReturnType<typeof useGalleryMessages>;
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
