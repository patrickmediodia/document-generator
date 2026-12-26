/* Deletes one template in the bin for good. */
import {useRef, useState} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';

import {purgeTemplate} from './bin-api';

interface Purge {
  isDeleting: boolean;
  /** Why the last attempt failed. */
  failure: string | undefined;
  confirm: () => void;
}

interface PurgeOptions {
  onPurged: () => void;
  /** The bin no longer has it. */
  onLeftBin: () => void;
}

export function usePurge(
  templateId: string,
  {onPurged, onLeftBin}: PurgeOptions,
): Purge {
  const [isDeleting, setIsDeleting] = useState(false);
  const [failure, setFailure] = useState<string>();
  // State alone would let a second request in before the page renders again.
  const sendingRef = useRef(false);
  const {newSignal} = useRequestSignal();

  async function send() {
    sendingRef.current = true;
    setIsDeleting(true);
    setFailure(undefined);

    const result = await purgeTemplate(templateId, newSignal());
    if (result.kind === 'cancelled') {
      return;
    }
    if (result.kind === 'ok') {
      onPurged();
      return;
    }
    if (result.kind === 'refused' && result.code === 'template_not_found') {
      onLeftBin();
      return;
    }
    sendingRef.current = false;
    setIsDeleting(false);
    setFailure(
      result.kind === 'refused'
        ? result.message
        : "The app didn't respond. Try again.",
    );
  }

  return {
    isDeleting,
    failure,
    confirm() {
      if (!sendingRef.current) {
        void send();
      }
    },
  };
}
