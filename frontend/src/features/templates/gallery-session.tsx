/* Keeps the gallery's state while another page shows. */
import {useMemo, useState} from 'react';
import type {ReactElement, ReactNode} from 'react';

import {GalleryContext} from './gallery-context';
import type {View} from './gallery-context';
import {useGalleryMessages} from './messages/use-gallery-messages';

export function GallerySession({
  inBin,
  children,
}: {
  inBin: boolean;
  children: ReactNode;
}): ReactElement {
  const [view, setView] = useState<View>('Gallery');
  const [search, setSearch] = useState('');
  const messages = useGalleryMessages(inBin);
  const [wasInBin, setWasInBin] = useState(inBin);
  const [fromBin, setFromBin] = useState(false);
  if (inBin !== wasInBin) {
    setWasInBin(inBin);
    setFromBin(wasInBin);
  }
  const session = useMemo(
    () => ({view, setView, search, setSearch, messages, fromBin}),
    [view, search, messages, fromBin],
  );
  return <GalleryContext value={session}>{children}</GalleryContext>;
}
