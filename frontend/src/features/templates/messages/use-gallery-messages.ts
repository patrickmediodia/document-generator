/* Keeps upload messages through a visit to the bin. */
import {useCallback, useLayoutEffect, useMemo, useRef} from 'react';

import {useLatestMessage} from '@/components/message';
import type {LatestMessage} from '@/components/message';
import type {GalleryMessage} from './gallery-message';

type Capture = (message: GalleryMessage) => void;

interface GalleryMessages extends LatestMessage<GalleryMessage> {
  beforeMove: (capture: Capture) => () => void;
  leftBin: (id: string) => void;
  watchBin: () => {removed: ReadonlySet<string>; stop: () => void};
}

export function useGalleryMessages(inBin: boolean): GalleryMessages {
  const latest = useLatestMessage<GalleryMessage>();
  const captureRef = useRef<Capture | undefined>(undefined);
  const beforeMove = useCallback((capture: Capture) => {
    captureRef.current = capture;
    return () => {
      captureRef.current = undefined;
    };
  }, []);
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
      beforeMove,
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
          if (message.movesCards === true) {
            captureRef.current?.(message);
          }
          latest.show(message);
        }
      },
    }),
    [latest, beforeMove],
  );
}
