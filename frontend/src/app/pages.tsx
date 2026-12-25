/*
 * Shows the page that the address asks for, and joins the gallery to the forms'
 * answers, which outlive both pages.
 */
import {makeStyles} from '@fluentui/react-components';
import {memo} from 'react';
import type {ReactElement} from 'react';

import {useDrafts} from '@/features/form/use-drafts';
import {useLeaveWarning} from '@/features/form/use-leave-warning';
import {GalleryPage} from '@/features/templates/gallery-page';

import {LazyFormPage} from './lazy-form-page';
import {usePageAddress} from './use-page-address';

// Typing in a form must not draw the hidden gallery again.
const Gallery = memo(GalleryPage);
const none: ReadonlySet<string> = new Set();

const useStyles = makeStyles({
  // The wrapper takes no part in the layout.
  shown: {display: 'contents'},
  away: {display: 'none'},
});

export function Pages(): ReactElement {
  const styles = useStyles();
  const {openId, leftId, galleryVisit} = usePageAddress();
  const {draftOf, unfinished, actions} = useDrafts();
  useLeaveWarning(unfinished.size > 0);

  const isInGallery = openId === undefined;

  return (
    <>
      {/*
        Once shown, the gallery stays while a form hides it, so that a running
        upload, its message and the search are there on the way back.
      */}
      {galleryVisit > 0 && (
        <div className={isInGallery ? styles.shown : styles.away}>
          <Gallery
            isShown={isInGallery}
            visit={galleryVisit}
            unfinished={isInGallery ? unfinished : none}
            returnedFrom={leftId}
            onRemoved={actions.discard}
          />
        </div>
      )}
      {/* A new page for every template, so nothing of another one stays. */}
      {!isInGallery && (
        <LazyFormPage
          key={openId}
          templateId={openId}
          draft={draftOf(openId)}
          actions={actions}
        />
      )}
    </>
  );
}
