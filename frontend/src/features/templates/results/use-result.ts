/* Holds the message about the last thing done. */
import {useState} from 'react';

import type {ResultMessage} from './result-message';

interface Result {
  /** The message, with a number that is new for every message. */
  result: {id: number; message: ResultMessage} | undefined;
  show: (message: ResultMessage) => void;
  /** Shows the message, if the one with this number is still on screen. */
  replace: (id: number, message: ResultMessage) => void;
  clear: () => void;
}

export function useResult(): Result {
  const [state, setState] = useState<{id: number; message?: ResultMessage}>({
    id: 0,
  });
  const {id, message} = state;

  return {
    result: message && {id, message},
    show: (next) => setState((last) => ({id: last.id + 1, message: next})),
    replace: (shown, next) =>
      setState((last) =>
        last.id === shown && last.message
          ? {id: shown + 1, message: next}
          : last,
      ),
    clear: () => setState((last) => ({id: last.id})),
  };
}

/** The bin can undo what a message says, so none is kept from before it. */
export function useForgetBehindBin(
  isBehindBin: boolean | undefined,
  forget: () => void,
): void {
  const [wasBehindBin, setWasBehindBin] = useState(isBehindBin);
  if (isBehindBin !== wasBehindBin) {
    setWasBehindBin(isBehindBin);
    if (isBehindBin === true) {
      forget();
    }
  }
}
