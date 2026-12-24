import {makeStyles, tokens} from '@fluentui/react-components';
import type {ReactElement} from 'react';

const useStyles = makeStyles({
  list: {
    marginBlock: tokens.spacingVerticalXS,
    paddingInlineStart: tokens.spacingHorizontalXL,
    overflowWrap: 'anywhere',
  },
});

export function NoticeList({notices}: {notices: string[]}): ReactElement {
  const styles = useStyles();
  // Notices have no identity of their own, and the same one can come twice.
  const items = notices.map((notice, position) => ({
    key: `${position}`,
    notice,
  }));

  return (
    <ul className={styles.list}>
      {items.map(({key, notice}) => (
        <li key={key}>{notice}</li>
      ))}
    </ul>
  );
}
