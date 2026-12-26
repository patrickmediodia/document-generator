/* The words of each result, as the parts of a message bar. */
import {makeStyles, MessageBarTitle, tokens} from '@fluentui/react-components';
import type {ReactElement, ReactNode} from 'react';

import {isolated} from '@/lib/isolate-name';
import {binWords, isBinResult} from './bin-words';
import {noticesOf} from './result-message';
import type {
  AlreadyStored,
  Gone,
  InRecycleBin,
  ResultMessage,
} from './result-message';
import {formatDate} from '../format-date';
import {shortFingerprint} from '../short-fingerprint';
import type {Notice} from '../template-answers';

const useStyles = makeStyles({
  hash: {fontFamily: tokens.fontFamilyMonospace},
  list: {
    marginBlock: tokens.spacingVerticalXS,
    paddingInlineStart: tokens.spacingHorizontalXL,
    overflowWrap: 'anywhere',
  },
});

function NoticeList({title, notices}: {title: string; notices: Notice[]}) {
  const styles = useStyles();
  // Notices have no identity of their own, and the same one can come twice.
  const items = notices.map(({message}, position) => ({
    key: `${position}`,
    message,
  }));

  return (
    items.length > 0 && (
      <>
        {` ${title}`}
        <ul className={styles.list}>
          {items.map(({key, message}) => (
            <li key={key}>{message}</li>
          ))}
        </ul>
      </>
    )
  );
}

function fieldsFound(fieldCount: number) {
  return `${fieldCount} ${fieldCount === 1 ? 'field' : 'fields'} found.`;
}

function Notices({notices, limit}: {notices: Notice[]; limit: number}) {
  const shown = notices.slice(0, limit);

  return (
    <>
      <NoticeList
        title="Please check:"
        notices={shown.filter(({isToCheck}) => isToCheck)}
      />
      <NoticeList
        title="These items were left as they are:"
        notices={shown.filter(({isToCheck}) => !isToCheck)}
      />
    </>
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

function uploadedTitle(name: string, notices: Notice[]) {
  const items = notices.length === 1 ? 'item' : 'items';
  const toCheck =
    notices.length > 0 ? `, with ${notices.length} ${items} to check` : '';
  return `${isolated(name)} uploaded${toCheck}.`;
}

function AlreadyStoredText({
  result: {template, upload},
}: {
  result: AlreadyStored;
}) {
  const styles = useStyles();

  return (
    <Titled title="This template is already here.">
      {`It is called "${isolated(template.name)}" and was uploaded on ${formatDate(template.uploaded_at)}. Your file "${isolated(upload.file.name)}" has the same fingerprint, `}
      <code className={styles.hash}>{shortFingerprint(template.sha256)}</code>
      {', so nothing was added.'}
    </Titled>
  );
}

function InRecycleBinText({
  result: {template, deletedAt, sameName, upload},
}: {
  result: InRecycleBin;
}) {
  const deleted = `It is called "${isolated(template.name)}" and was deleted on ${formatDate(deletedAt)}.`;
  if (sameName) {
    return (
      <Titled title="This file is in the recycle bin.">
        {`Nothing was added. ${deleted} Another template is called "${isolated(sameName.name)}" now, and may have replaced it.`}
      </Titled>
    );
  }
  return (
    <Titled title="This template is in the recycle bin.">
      {`${deleted} Your file "${isolated(upload.file.name)}" is exactly the same, so nothing was added.`}
    </Titled>
  );
}

function GoneText({result: {name, inRecycleBin}}: {result: Gone}) {
  if (inRecycleBin) {
    return (
      <MessageBarTitle>{`"${isolated(name)}" has just been moved to the recycle bin.`}</MessageBarTitle>
    );
  }
  return (
    <Titled title={`"${isolated(name)}" has just been deleted.`}>
      You can upload your file again.
    </Titled>
  );
}

/** What comes before the notices. */
function ResultSummary({result}: {result: ResultMessage}): ReactElement {
  if (isBinResult(result)) {
    const {title, text} = binWords(result);
    return <Titled title={title}>{text}</Titled>;
  }
  switch (result.kind) {
    case 'uploaded':
      return (
        <Titled title={uploadedTitle(result.name, result.notices)}>
          <span>{fieldsFound(result.fieldCount)}</span>
        </Titled>
      );
    case 'alreadyStored':
      return <AlreadyStoredText result={result} />;
    case 'inRecycleBin':
      return <InRecycleBinText result={result} />;
    case 'inLibrary':
      return (
        <Titled title="Your file is in the library.">
          {`It is called "${isolated(result.template.name)}". ${fieldsFound(result.template.field_count)}`}
        </Titled>
      );
    case 'gone':
      return <GoneText result={result} />;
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
      <Notices notices={noticesOf(result)} limit={noticeLimit} />
    </>
  );
}
