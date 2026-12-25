/* A form's heading, which takes focus and names the browser's tab. */
import {
  Body1,
  makeStyles,
  tokens,
  typographyStyles,
} from '@fluentui/react-components';
import {useEffect, useRef} from 'react';
import type {ReactElement} from 'react';

import {belowSmall} from '@/components/breakpoints';

const useStyles = makeStyles({
  header: {
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalXS,
  },
  name: {
    ...typographyStyles.title2,
    margin: 0,
    overflowWrap: 'anywhere',
    [belowSmall]: typographyStyles.title3,
  },
  introduction: {color: tokens.colorNeutralForeground2},
});

export function FormHeader({name}: {name: string}): ReactElement {
  const styles = useStyles();
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const before = document.title;
    document.title = `${name} - Documents Generator`;
    headingRef.current?.focus();
    return () => {
      document.title = before;
    };
  }, [name]);

  return (
    <header className={styles.header}>
      <h1 ref={headingRef} tabIndex={-1} className={styles.name}>
        {name}
      </h1>
      <Body1 className={styles.introduction}>
        Fill in the fields, then download the finished Word document.
      </Body1>
    </header>
  );
}
