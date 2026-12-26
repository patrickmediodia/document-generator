/* Runs one request at a time for each template, however often it is asked. */
import {useEffect, useRef, useState} from 'react';

export interface Pending {
  /** The templates that a request is running for. */
  pending: ReadonlySet<string>;
  /** Ignored while one runs for this template. */
  run: (
    templateId: string,
    request: (signal: AbortSignal) => Promise<void>,
  ) => void;
}

export function usePending(): Pending {
  const [pending, setPending] = useState<ReadonlySet<string>>(() => new Set());
  // State alone would let a second request in before the page renders again.
  const controllersRef = useRef(new Map<string, AbortController>());

  useEffect(() => {
    const controllers = controllersRef.current;
    return () => controllers.forEach((controller) => controller.abort());
  }, []);

  function publish() {
    setPending(new Set(controllersRef.current.keys()));
  }

  return {
    pending,
    run(templateId, request) {
      if (controllersRef.current.has(templateId)) {
        return;
      }
      const controller = new AbortController();
      controllersRef.current.set(templateId, controller);
      publish();
      void request(controller.signal).finally(() => {
        controllersRef.current.delete(templateId);
        publish();
      });
    },
  };
}
