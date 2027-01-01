/* Copies a text, and remembers whether the browser did. */
import {useRef, useState} from 'react';

interface Copying {
  /** How the latest attempt ended. */
  outcome: 'copied' | 'refused' | undefined;
  copy: () => void;
}

export function useCopy(text: string): Copying {
  const [outcome, setOutcome] = useState<Copying['outcome']>();

  const latestRef = useRef(0);

  async function write(): Promise<Copying['outcome']> {
    try {
      // A page that is not secure has no clipboard, which this also catches.
      await navigator.clipboard.writeText(text);
      return 'copied';
    } catch {
      return 'refused';
    }
  }

  return {
    outcome,
    copy() {
      latestRef.current += 1;
      const attempt = latestRef.current;
      setOutcome(undefined);
      void write().then((result) => {
        if (latestRef.current === attempt) {
          setOutcome(result);
        }
      });
    },
  };
}
