import {makeStyles, tokens, typographyStyles} from '@fluentui/react-components';
import type {ReactElement, ReactNode, Ref} from 'react';

import {belowSmall} from '@/components/breakpoints';

const useStyles = makeStyles({
  toolbar: {
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    columnGap: tokens.spacingHorizontalL,
    rowGap: tokens.spacingVerticalM,
  },
  heading: {
    ...typographyStyles.title2,
    margin: 0,
    marginInlineEnd: 'auto',
    [belowSmall]: typographyStyles.title3,
  },
});

interface GalleryToolbarProps {
  headingRef: Ref<HTMLHeadingElement>;
  /** The upload button, and the search box when there is something to search. */
  children: ReactNode;
}

export function GalleryToolbar({
  headingRef,
  children,
}: GalleryToolbarProps): ReactElement {
  const styles = useStyles();

  return (
    <div className={styles.toolbar}>
      <h1 ref={headingRef} tabIndex={-1} className={styles.heading}>
        Templates
      </h1>
      {children}
    </div>
  );
}
