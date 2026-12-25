/* What the message bar says about the last upload or deletion. */
import type {TemplateSummary} from '../template-answers';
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
  notices: string[];
  upload: Upload;
}

export type ResultMessage =
  | {kind: 'uploaded'; name: string; fieldCount: number; notices: string[]}
  | AlreadyStored
  /** Stored by this attempt or the one that got no answer. */
  | {kind: 'inLibrary'; template: TemplateSummary; notices: string[]}
  /** The stored template went away before it could be shown. */
  | {kind: 'gone'; name: string; upload: Upload}
  | FailedUpload
  | {kind: 'deleted'; name: string};

/** The items that the API left as they were. */
export function noticesOf(message: ResultMessage): string[] {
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
