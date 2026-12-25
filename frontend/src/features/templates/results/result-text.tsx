/* The words of each result, as the parts of a message bar. */
import {makeStyles, MessageBarTitle, tokens} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import type {ResultMessage} from './result-message';

const useStyles = makeStyles({
  list: {
    marginBlock: tokens.spacingVerticalXS,
    paddingInlineStart: tokens.spacingHorizontalXL,
    overflowWrap: 'anywhere',
  },
});

function NoticeList({notices}: {notices: string[]}): ReactElement {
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

type Uploaded = Extract<ResultMessage, {kind: 'uploaded'}>;

function UploadedText({
  result: {name, fieldCount, notices},
  noticeLimit,
}: {
  result: Uploaded;
  noticeLimit: number;
}) {
  const items = notices.length === 1 ? 'item' : 'items';
  const toCheck =
    notices.length > 0 ? `, with ${notices.length} ${items} to check` : '';
  const fields = fieldCount === 1 ? 'field' : 'fields';

  return (
    <>
      {/* The space keeps a screen reader from joining title and text. */}
      <MessageBarTitle>{`${name} uploaded${toCheck}.`} </MessageBarTitle>
      <span>{`${fieldCount} ${fields} found.`}</span>
      {notices.length > 0 && (
        <>
          {' These items were left as they are:'}
          <NoticeList notices={notices.slice(0, noticeLimit)} />
        </>
      )}
    </>
  );
}

interface ResultTextProps {
  result: ResultMessage;
  noticeLimit: number;
}

export function ResultText({
  result,
  noticeLimit,
}: ResultTextProps): ReactElement {
  if (result.kind === 'uploaded') {
    return <UploadedText result={result} noticeLimit={noticeLimit} />;
  }
  if (result.kind === 'deleted') {
    return <MessageBarTitle>{`${result.name} deleted.`}</MessageBarTitle>;
  }
  return (
    <>
      <MessageBarTitle>{result.title} </MessageBarTitle>
      {result.reason}
    </>
  );
}
