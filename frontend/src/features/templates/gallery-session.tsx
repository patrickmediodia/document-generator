/* Keeps the gallery's state while another page shows. */
import {useMemo, useState} from 'react';
import type {ReactElement, ReactNode} from 'react';

import {GalleryContext} from './gallery-context';
import {useResult} from './results/use-result';

export function GallerySession({
  inBin,
  children,
}: {
  inBin: boolean;
  children: ReactNode;
}): ReactElement {
  const [search, setSearch] = useState('');
  const messages = useResult();
  const [wasInBin, setWasInBin] = useState(inBin);
  const [fromBin, setFromBin] = useState(false);
  if (inBin !== wasInBin) {
    setWasInBin(inBin);
    setFromBin(wasInBin);
    if (inBin) {
      // The bin can undo what a message says.
      messages.clear();
    }
  }
  const session = useMemo(
    () => ({search, setSearch, messages, fromBin}),
    [search, messages, fromBin],
  );
  return <GalleryContext value={session}>{children}</GalleryContext>;
}
