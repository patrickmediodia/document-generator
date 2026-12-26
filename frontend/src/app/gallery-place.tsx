/* Keeps the gallery in its place, also while the recycle bin shows instead. */
import {makeStyles, mergeClasses} from '@fluentui/react-components';
import {memo, useState} from 'react';
import type {ComponentProps, ReactElement} from 'react';

import {GalleryPage} from '@/features/templates/gallery-page';

// Typing in a form must not draw the gallery again.
const Gallery = memo(GalleryPage);

const useStyles = makeStyles({
  // Lets the gallery be the window's own.
  gallery: {display: 'contents'},
  hidden: {display: 'none'},
});

type GalleryPlaceProps = ComponentProps<typeof GalleryPage> & {
  isHidden: boolean;
};

/**
 * The gallery asks for nothing until it is first shown, and then stays, with
 * its messages and an upload that runs.
 */
export function GalleryPlace({
  isHidden,
  ...gallery
}: GalleryPlaceProps): ReactElement | null {
  const styles = useStyles();
  const [hasGallery, setHasGallery] = useState(!isHidden);
  if (!isHidden && !hasGallery) {
    setHasGallery(true);
  }

  return hasGallery ? (
    <div className={mergeClasses(styles.gallery, isHidden && styles.hidden)}>
      <Gallery {...gallery} isBehindBin={isHidden} />
    </div>
  ) : null;
}
