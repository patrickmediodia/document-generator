/* Keeps the gallery's state while another page shows. */
import {useMemo, useState} from 'react';
import type {ReactElement, ReactNode} from 'react';

import {GalleryContext} from './gallery-context';
import {useGalleryMessages} from './messages/use-gallery-messages';

export function GallerySession({
  inBin,
  children,
}: {
  inBin: boolean;
  children: ReactNode;
}): ReactElement {
  const [search, setSearch] = useState('');
  const messages = useGalleryMessages(inBin);
  const [wasInBin, setWasInBin] = useState(inBin);
  const [fromBin, setFromBin] = useState(false);
  if (inBin !== wasInBin) {
    setWasInBin(inBin);
    setFromBin(wasInBin);
  }
  const session = useMemo(
    () => ({search, setSearch, messages, fromBin}),
    [search, messages, fromBin],
  );
  return <GalleryContext value={session}>{children}</GalleryContext>;
}
