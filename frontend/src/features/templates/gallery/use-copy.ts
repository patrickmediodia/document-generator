/* Copies a text, and remembers whether the browser did. */
import {useState} from 'react';

interface Copying {
  /** How the latest attempt ended. */
  outcome: 'copied' | 'refused' | undefined;
  copy: () => void;
}

export function useCopy(text: string): Copying {
  const [outcome, setOutcome] = useState<Copying['outcome']>();

  async function write() {
    try {
      // A page that is not secure has no clipboard, which this also catches.
      await navigator.clipboard.writeText(text);
      setOutcome('copied');
    } catch {
      setOutcome('refused');
    }
  }

  return {
    outcome,
    copy() {
      void write();
    },
  };
}
