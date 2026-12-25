/*
 * Shows the gallery, with the form that the address asks for over it, and keeps
 * a form that holds something from closing unasked.
 */
import {memo, useState} from 'react';
import type {ReactElement} from 'react';

import {useLeaveWarning} from '@/features/form/use-leave-warning';
import {GalleryPage} from '@/features/templates/gallery-page';

import {FormDrawer} from './form-drawer';
import {LazyFormPage} from './lazy-form-page';
import {usePageAddress} from './use-page-address';
import {usePageRestore} from './use-page-restore';

// Typing in a form must not draw the gallery again.
const Gallery = memo(GalleryPage);

export function Pages(): ReactElement {
  // Whether closing the form would lose something, which the form tells.
  const [hasSomethingToLose, setHasSomethingToLose] = useState(false);
  const {openId, leftId, galleryVisit, isAsking, close, stay, leave} =
    usePageAddress(hasSomethingToLose);
  useLeaveWarning(hasSomethingToLose && openId !== undefined);
  const [restoreCount, setRestoreCount] = useState(0);
  // A page that comes back must not bring its answers with it.
  usePageRestore(() => {
    stay();
    setRestoreCount((count) => count + 1);
  });
  // The form in the drawer, which stays while the drawer slides away.
  const [drawn, setDrawn] = useState({id: openId, visit: galleryVisit});
  if (
    openId !== undefined &&
    (openId !== drawn.id || galleryVisit !== drawn.visit)
  ) {
    setDrawn({id: openId, visit: galleryVisit});
  }

  return (
    <>
      <Gallery
        isShown={drawn.id === undefined}
        visit={galleryVisit}
        returnedFrom={leftId}
      />
      <FormDrawer
        isOpen={openId !== undefined}
        onClose={close}
        onGone={() => setDrawn((last) => ({...last, id: undefined}))}
      >
        {/* A new form for every opening, so nothing of another one stays. */}
        {drawn.id !== undefined && (
          <LazyFormPage
            key={`${drawn.id} ${drawn.visit} ${restoreCount}`}
            templateId={drawn.id}
            closing={{
              isAsked: isAsking,
              onStay: stay,
              onDiscard: leave,
              onHasSomethingToLose: setHasSomethingToLose,
            }}
          />
        )}
      </FormDrawer>
    </>
  );
}
