/*
 * Shows the gallery or the recycle bin, with the form that the address asks for
 * over it, and keeps a form that holds something from closing unasked.
 */
import {useCallback, useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {useLeaveWarning} from '@/features/form/use-leave-warning';
import {useTemplateLists} from '@/features/templates/template-lists';

import {FormDrawer} from './form-drawer';
import {GallerySession} from '@/features/templates/gallery-session';
import {GalleryPage} from '@/features/templates/gallery-page';
import {LazyBinPage} from './lazy-bin-page';
import {LazyFormPage} from './lazy-form-page';
import {usePageAddress} from './use-page-address';
import {usePageRestore} from './use-page-restore';

export function Pages(): ReactElement {
  // Whether closing the form would lose something, which the form answers.
  const checkRef = useRef<() => boolean>(null);
  const hasSomethingToLose = useCallback(
    () => checkRef.current?.() === true,
    [],
  );
  const {openId, leftId, showsBin, galleryVisit, ...address} = usePageAddress(
    hasSomethingToLose,
    useTemplateLists().refresh,
  );
  const {isAsking, close, stay, leave} = address;
  useLeaveWarning(openId !== undefined, hasSomethingToLose);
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
    <GallerySession inBin={showsBin}>
      {!showsBin && (
        <GalleryPage
          isShown={!showsBin && drawn.id === undefined}
          returnedFrom={leftId}
        />
      )}
      {showsBin && <LazyBinPage />}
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
              checkRef,
            }}
          />
        )}
      </FormDrawer>
    </GallerySession>
  );
}
