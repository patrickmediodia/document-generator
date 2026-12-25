/*
 * Shows the gallery, with the form that the address asks for over it, and joins
 * the two to the forms' answers, which outlive both.
 */
import {memo, useState} from 'react';
import type {ReactElement} from 'react';

import {useDrafts} from '@/features/form/use-drafts';
import {useLeaveWarning} from '@/features/form/use-leave-warning';
import {GalleryPage} from '@/features/templates/gallery-page';

import {FormDrawer} from './form-drawer';
import {LazyFormPage} from './lazy-form-page';
import {usePageAddress} from './use-page-address';

// Typing in a form must not draw the gallery again.
const Gallery = memo(GalleryPage);

export function Pages(): ReactElement {
  const {openId, leftId, galleryVisit, close} = usePageAddress();
  const {draftOf, unfinished, actions} = useDrafts();
  useLeaveWarning(unfinished.size > 0);
  // The form in the drawer, which stays while the drawer slides away.
  const [drawnId, setDrawnId] = useState(openId);
  if (openId !== undefined && openId !== drawnId) {
    setDrawnId(openId);
  }

  return (
    <>
      <Gallery
        isShown={drawnId === undefined}
        visit={galleryVisit}
        unfinished={unfinished}
        returnedFrom={leftId}
        onRemoved={actions.discard}
      />
      <FormDrawer
        isOpen={openId !== undefined}
        onClose={close}
        onGone={() => setDrawnId(undefined)}
      >
        {/* A new form for every template, so nothing of another one stays. */}
        {drawnId !== undefined && (
          <LazyFormPage
            key={drawnId}
            templateId={drawnId}
            draft={draftOf(drawnId)}
            actions={actions}
          />
        )}
      </FormDrawer>
    </>
  );
}
