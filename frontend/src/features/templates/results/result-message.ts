/* What the message bar says about the last upload or deletion. */
import type {Upload} from '../templates-api';

/** What the person can do about a failed upload. */
export type Recovery =
  | {action: 'choose'; label: 'Choose a file' | 'Choose another file'}
  | {action: 'retry'; upload: Upload}
  | {action: 'refresh'};

export interface FailedUpload {
  kind: 'uploadFailed';
  title: string;
  reason: string;
  recovery: Recovery;
}

export type ResultMessage =
  | {kind: 'uploaded'; name: string; fieldCount: number; notices: string[]}
  | FailedUpload
  | {kind: 'deleted'; name: string};
