/* The words of each result, as the parts of a message bar. */
import {makeStyles, MessageBarTitle, tokens} from '@fluentui/react-components';
import type {ReactElement, ReactNode} from 'react';

import {noticesOf} from './result-message';
import type {AlreadyStored, ResultMessage} from './result-message';
import {formatDate} from '../format-date';
import {shortFingerprint} from '../short-fingerprint';

const useStyles = makeStyles({
  hash: {fontFamily: tokens.fontFamilyMonospace},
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

function fieldsFound(fieldCount: number) {
  return `${fieldCount} ${fieldCount === 1 ? 'field' : 'fields'} found.`;
}

function LeftOut({notices, limit}: {notices: string[]; limit: number}) {
  return (
    notices.length > 0 && (
      <>
        {' These items were left as they are:'}
        <NoticeList notices={notices.slice(0, limit)} />
      </>
    )
  );
}

/** A title and its text. The space keeps a screen reader from joining them. */
function Titled({title, children}: {title: string; children?: ReactNode}) {
  return (
    <>
      <MessageBarTitle>{title} </MessageBarTitle>
      {children}
    </>
  );
}

function uploadedTitle(name: string, notices: string[]) {
  const items = notices.length === 1 ? 'item' : 'items';
  const toCheck =
    notices.length > 0 ? `, with ${notices.length} ${items} to check` : '';
  return `${name} uploaded${toCheck}.`;
}

function AlreadyStoredText({
  result: {template, upload},
}: {
  result: AlreadyStored;
}) {
  const styles = useStyles();

  return (
    <Titled title="This template is already here.">
      {`It is called "${template.name}" and was uploaded on ${formatDate(template.uploaded_at)}. Your file "${upload.file.name}" has the same fingerprint, `}
      <code className={styles.hash}>{shortFingerprint(template.sha256)}</code>
      {', so nothing was added.'}
    </Titled>
  );
}

/** What comes before the items left out. */
function ResultSummary({result}: {result: ResultMessage}): ReactElement {
  switch (result.kind) {
    case 'uploaded':
      return (
        <Titled title={uploadedTitle(result.name, result.notices)}>
          <span>{fieldsFound(result.fieldCount)}</span>
        </Titled>
      );
    case 'alreadyStored':
      return <AlreadyStoredText result={result} />;
    case 'inLibrary':
      return (
        <Titled title="Your file is in the library.">
          {`It is called "${result.template.name}". ${fieldsFound(result.template.field_count)}`}
        </Titled>
      );
    case 'gone':
      return (
        <Titled title={`"${result.name}" has just been deleted.`}>
          You can upload your file again.
        </Titled>
      );
    case 'deleted':
      return <MessageBarTitle>{`${result.name} deleted.`}</MessageBarTitle>;
    case 'uploadFailed':
      return <Titled title={result.title}>{result.reason}</Titled>;
  }
}

interface ResultTextProps {
  result: ResultMessage;
  noticeLimit: number;
}

export function ResultText({
  result,
  noticeLimit,
}: ResultTextProps): ReactElement {
  return (
    <>
      <ResultSummary result={result} />
      <LeftOut notices={noticesOf(result)} limit={noticeLimit} />
    </>
  );
}
