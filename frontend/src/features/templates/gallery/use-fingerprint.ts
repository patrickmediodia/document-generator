/* Shares one open fingerprint across the triggers in a grid or preview. */
import type {Dispatch, SetStateAction} from 'react';
import {useState} from 'react';

interface Selection {
  id: string;
  mode: 'hover' | 'focus' | 'pinned';
}

export interface FingerprintState {
  selection: Selection | undefined;
  setSelection: Dispatch<SetStateAction<Selection | undefined>>;
}

export function useFingerprint(): FingerprintState {
  const [selection, setSelection] = useState<Selection>();
  return {selection, setSelection};
}
