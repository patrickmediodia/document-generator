import {useState} from 'react';

import type {ResultMessage} from './result-message';

interface Result {
  /** The message, with a number that is new for every message. */
  result: {id: number; message: ResultMessage} | undefined;
  show: (message: ResultMessage) => void;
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
    clear: () => setState((last) => ({id: last.id})),
  };
}
