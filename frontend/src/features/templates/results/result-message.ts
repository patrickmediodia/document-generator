/* What a message bar says about the last upload, deletion or restore. */
import type {TemplateName} from '@/lib/template-name';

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
  /** The gallery's template with the name of the deleted one. */
  sameName?: TemplateName;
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

/** Moving a template to or from the recycle bin did not work. */
export interface ActionFailed {
  kind: 'actionFailed';
  action: 'delete' | 'restore';
  template: TemplateName;
  title: string;
  reason: string;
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
  | {kind: 'binned'; template: TemplateName}
  | {kind: 'restored'; templateId: string; oldName: string; name: string}
  /** Removed for good by someone else, or by its days running out. */
  | {kind: 'purged'; name: string}
  | {kind: 'removedForGood'; name: string}
  /** "Delete for good" came too late. */
  | {kind: 'leftBin'; name: string}
  | ActionFailed;

/** What the API had to say about the items of an upload. */
export function noticesOf(message: ResultMessage): Notice[] {
  return 'notices' in message ? message.notices : [];
}

function cardOf(message: ResultMessage): string | undefined {
  if (message.kind === 'restored') {
    return message.templateId;
  }
  if (message.kind === 'inRecycleBin') {
    return message.sameName?.id;
  }
  return message.kind === 'alreadyStored' || message.kind === 'inLibrary'
    ? message.template.id
    : undefined;
}

/** The template whose card the message points to. */
export function markedId(
  result: {message: ResultMessage} | undefined,
): string | undefined {
  return result && cardOf(result.message);
}
