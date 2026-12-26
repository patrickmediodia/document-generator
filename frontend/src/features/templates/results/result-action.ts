/* Which button a message offers, and what it does. */
import type {
  AlreadyStored,
  Gone,
  Recovery,
  ResultMessage,
} from './result-message';
import type {Upload} from '../templates-api';

export interface ResultHandlers {
  onChooseFile: () => void;
  onUpload: (upload: Upload, unanswered: boolean) => void;
  onShowTemplate: (stored: AlreadyStored) => void;
}

interface ResultAction {
  label: string;
  run: (handlers: ResultHandlers) => void;
}

function recoveryAction(recovery: Recovery): ResultAction {
  return recovery.action === 'choose'
    ? {label: recovery.label, run: ({onChooseFile}) => onChooseFile()}
    : {
        label: 'Try again',
        run: ({onUpload}) => onUpload(recovery.upload, recovery.unanswered),
      };
}

function goneAction(message: Gone): ResultAction | null {
  return message.inRecycleBin
    ? null
    : {
        label: 'Upload again',
        run: ({onUpload}) => onUpload(message.upload, false),
      };
}

export function resultAction(message: ResultMessage): ResultAction | null {
  switch (message.kind) {
    case 'uploadFailed':
      return recoveryAction(message.recovery);
    case 'alreadyStored':
      return {
        label: 'Show template',
        run: ({onShowTemplate}) => onShowTemplate(message),
      };
    case 'gone':
      return goneAction(message);
    case 'uploaded':
    case 'inRecycleBin':
    case 'inLibrary':
    case 'deleted':
      break;
  }
  return null;
}
