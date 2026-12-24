import {
  Button,
  makeStyles,
  tokens,
  typographyStyles,
} from '@fluentui/react-components';
import {ArrowUploadRegular} from '@fluentui/react-icons';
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
  uploadDisabled: boolean;
  /** The search box, when there is something to search. */
  children: ReactNode;
}

export function GalleryToolbar({
  headingRef,
  uploadDisabled,
  children,
}: GalleryToolbarProps): ReactElement {
  const styles = useStyles();

  return (
    <div className={styles.toolbar}>
      <h1 ref={headingRef} tabIndex={-1} className={styles.heading}>
        Templates
      </h1>
      <Button
        appearance="primary"
        icon={<ArrowUploadRegular />}
        disabled={uploadDisabled}
      >
        Upload
      </Button>
      {children}
    </div>
  );
}
