/* What every state of a form's page has: the way back to the gallery. */
import {
  Link,
  makeStyles,
  tokens,
  useMergedRefs,
} from '@fluentui/react-components';
import {ArrowLeftRegular} from '@fluentui/react-icons';
import type {ReactElement, ReactNode, RefObject} from 'react';

import {galleryAddress} from '@/lib/addresses';

import {Column} from './column';

const useStyles = makeStyles({
  page: {
    flexGrow: 1,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalL,
    paddingTop: tokens.spacingVerticalL,
  },
  back: {
    display: 'inline-flex',
    alignItems: 'center',
    columnGap: tokens.spacingHorizontalXS,
  },
});

interface FormFrameProps {
  children: ReactNode;
  backRef?: RefObject<HTMLAnchorElement | null>;
}

export function FormFrame({children, backRef}: FormFrameProps): ReactElement {
  const styles = useStyles();
  // Fluent types this ref as never with React 19.3 types, which still allow the
  // callback ref that this returns.
  const linkRef = useMergedRefs(backRef);

  return (
    <main className={styles.page}>
      <Column>
        <Link ref={linkRef} className={styles.back} href={galleryAddress}>
          <ArrowLeftRegular aria-hidden="true" />
          Templates
        </Link>
      </Column>
      {children}
    </main>
  );
}
