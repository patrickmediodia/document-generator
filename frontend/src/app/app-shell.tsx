/* Keeps the gallery session across pages and applies their head tags. */
import {HeadContent, Outlet, useMatch} from '@tanstack/react-router';
import type {ReactElement} from 'react';

import {GallerySession} from '@/features/templates/gallery-session';

export function AppShell(): ReactElement {
  const bin = useMatch({
    from: '/recycle-bin',
    shouldThrow: false,
    select: () => true,
  });
  return (
    <GallerySession inBin={bin === true}>
      <HeadContent />
      <Outlet />
    </GallerySession>
  );
}
