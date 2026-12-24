/* The words of each result, as the parts of a message bar. */
import {MessageBarTitle} from '@fluentui/react-components';
import type {ReactElement} from 'react';

import {NoticeList} from './notice-list';
import type {ResultMessage} from './result-message';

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
