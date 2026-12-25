import {useEffect, useRef} from 'react';

/**
 * Gives a signal for one request at a time. It aborts when the component that
 * made the request is gone.
 */
export function useRequestSignal(): () => AbortSignal {
  const latestRef = useRef<AbortController>(null);

  useEffect(() => () => latestRef.current?.abort(), []);

  return () => {
    latestRef.current = new AbortController();
    return latestRef.current.signal;
  };
}
