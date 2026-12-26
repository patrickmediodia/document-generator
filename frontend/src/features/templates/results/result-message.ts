/* What the message bar says about the last upload or deletion. */
import type {Notice, TemplateSummary} from '../template-answers';
import type {Upload} from '../templates-api';

/** What the person can do about a failed upload. */
export type Recovery =
  | {action: 'choose'; label: 'Choose a file' | 'Choose another file'}
  | {
      action: 'retry';
      upload: Upload;
      /** An attempt got no answer, so the file may be in the library. */
      unanswered: boolean;
    };

export interface FailedUpload {
  kind: 'uploadFailed';
  title: string;
  reason: string;
  recovery: Recovery;
}

/** The file was in the library, and someone else may have put it there. */
export interface AlreadyStored {
  kind: 'alreadyStored';
  template: TemplateSummary;
  notices: Notice[];
  upload: Upload;
}

/** The file's template is in the recycle bin, so nothing was added. */
export interface InRecycleBin {
  kind: 'inRecycleBin';
  template: TemplateSummary;
  deletedAt: string;
  notices: Notice[];
  upload: Upload;
}

export interface Gone {
  kind: 'gone';
  name: string;
  /** It is in the recycle bin, so uploading the file again adds nothing. */
  inRecycleBin: boolean;
  upload: Upload;
}

export type ResultMessage =
  | {kind: 'uploaded'; name: string; fieldCount: number; notices: Notice[]}
  | AlreadyStored
  | InRecycleBin
  /** Stored by this attempt or the one that got no answer. */
  | {kind: 'inLibrary'; template: TemplateSummary; notices: Notice[]}
  /** The stored template went away before it could be shown. */
  | Gone
  | FailedUpload
  | {kind: 'deleted'; name: string};

/** What the API had to say about the items of an upload. */
export function noticesOf(message: ResultMessage): Notice[] {
  return 'notices' in message ? message.notices : [];
}

/** The template whose card the message points to. */
export function markedId(
  result: {message: ResultMessage} | undefined,
): string | undefined {
  const message = result?.message;
  return message?.kind === 'alreadyStored' || message?.kind === 'inLibrary'
    ? message.template.id
    : undefined;
}
