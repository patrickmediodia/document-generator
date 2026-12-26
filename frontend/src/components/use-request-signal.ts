/* Signals the end of a request that is no longer wanted. */
import {useEffect, useRef} from 'react';

/**
 * Gives a signal for one request at a time. It aborts when asked, and when the
 * component that made the request is gone.
 */
export function useRequestSignal(): {
  newSignal: () => AbortSignal;
  abort: () => void;
} {
  const latestRef = useRef<AbortController>(null);

  useEffect(() => () => latestRef.current?.abort(), []);

  return {
    newSignal() {
      latestRef.current = new AbortController();
      return latestRef.current.signal;
    },
    abort() {
      latestRef.current?.abort();
    },
  };
}
