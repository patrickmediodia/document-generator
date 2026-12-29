/* Keeps upload messages through a visit to the bin. */
import {useLayoutEffect, useMemo, useRef} from 'react';

import {useLatestMessage} from '@/components/message';
import type {LatestMessage} from '@/components/message';
import type {GalleryMessage} from './gallery-message';

interface GalleryMessages extends LatestMessage<GalleryMessage> {
  leftBin: (id: string) => void;
  watchBin: () => {removed: ReadonlySet<string>; stop: () => void};
}

export function useGalleryMessages(inBin: boolean): GalleryMessages {
  const latest = useLatestMessage<GalleryMessage>();
  const pendingRef = useRef(new Set<Set<string>>());
  const inBinRef = useRef(inBin);
  useLayoutEffect(() => {
    inBinRef.current = inBin;
  }, [inBin]);
  if (inBin && latest.message?.about === 'change') {
    latest.clear();
  }
  return useMemo<GalleryMessages>(
    () => ({
      ...latest,
      leftBin(id) {
        latest.clear((message) => message.binnedId === id);
        for (const removed of pendingRef.current) {
          removed.add(id);
        }
      },
      watchBin() {
        const removed = new Set<string>();
        pendingRef.current.add(removed);
        return {
          removed,
          stop() {
            pendingRef.current.delete(removed);
          },
        };
      },
      show(message) {
        if (!inBinRef.current || message.about === 'upload') {
          latest.show(message);
        }
      },
    }),
    [latest],
  );
}
