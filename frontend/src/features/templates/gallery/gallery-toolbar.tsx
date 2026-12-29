/* The gallery's heading, the way to the recycle bin and its controls. */
import {
  makeStyles,
  tokens,
  typographyStyles,
  useMergedRefs,
} from '@fluentui/react-components';
import {BinRecycleRegular} from '@fluentui/react-icons';
import type {ReactElement, ReactNode, Ref} from 'react';

import {belowSmall} from '@/components/breakpoints';
import {AppButton} from '@/components/app-links';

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
  binLinkRef: Ref<HTMLAnchorElement>;
  /** The upload button, and the search box when there is something to search. */
  children: ReactNode;
}

export function GalleryToolbar({
  headingRef,
  binLinkRef,
  children,
}: GalleryToolbarProps): ReactElement {
  const styles = useStyles();
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const linkRef = useMergedRefs(binLinkRef);

  return (
    <div className={styles.toolbar}>
      <h1 ref={headingRef} tabIndex={-1} className={styles.heading}>
        Templates
      </h1>
      <AppButton
        ref={linkRef}
        appearance="subtle"
        icon={<BinRecycleRegular />}
        to="/recycle-bin"
      >
        Recycle bin
      </AppButton>
      {children}
    </div>
  );
}
