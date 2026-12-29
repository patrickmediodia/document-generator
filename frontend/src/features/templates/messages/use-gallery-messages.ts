/* Keeps upload messages through a visit to the bin. */
import {useLayoutEffect, useMemo, useRef} from 'react';

import {useLatestMessage} from '@/components/message';
import type {LatestMessage} from '@/components/message';
import type {GalleryMessage} from './gallery-message';

export function useGalleryMessages(
  inBin: boolean,
): LatestMessage<GalleryMessage> {
  const latest = useLatestMessage<GalleryMessage>();
  const inBinRef = useRef(inBin);
  useLayoutEffect(() => {
    inBinRef.current = inBin;
  }, [inBin]);
  if (inBin && latest.message?.about === 'change') {
    latest.clear();
  }
  return useMemo<LatestMessage<GalleryMessage>>(
    () => ({
      ...latest,
      show(message) {
        if (!inBinRef.current || message.about === 'upload') {
          latest.show(message);
        }
      },
    }),
    [latest],
  );
}
