/* Which buttons a message offers, and what they do. */
import type {TemplateName} from '@/lib/template-name';

import {isBinResult} from './bin-words';
import type {BinResult} from './bin-words';
import type {
  ActionFailed,
  Gone,
  InRecycleBin,
  Recovery,
  ResultMessage,
} from './result-message';
import type {Upload} from '../templates-api';

export interface ResultHandlers {
  onChooseFile: () => void;
  onUpload: (upload: Upload, unanswered: boolean) => void;
  /** Moves to the card of a template that the file or its name is like. */
  onShowTemplate: (shown: {template: TemplateName; upload: Upload}) => void;
  onDelete: (template: TemplateName) => void;
  onRestore: (template: TemplateName) => void;
  /** Restores what has just been deleted. */
  onUndo: (template: TemplateName) => void;
}

interface ResultAction {
  label: string;
  /** The template that a request of this button is about. */
  templateId?: string;
  run: (handlers: Partial<ResultHandlers>) => void;
}

function recoveryAction(recovery: Recovery): ResultAction {
  return recovery.action === 'choose'
    ? {label: recovery.label, run: ({onChooseFile}) => onChooseFile?.()}
    : {
        label: 'Try again',
        run: ({onUpload}) => onUpload?.(recovery.upload, recovery.unanswered),
      };
}

function goneActions(message: Gone): ResultAction[] {
  return message.inRecycleBin
    ? []
    : [
        {
          label: 'Upload again',
          run: ({onUpload}) => onUpload?.(message.upload, false),
        },
      ];
}

function restoreAction(label: string, template: TemplateName): ResultAction {
  return {
    label,
    templateId: template.id,
    run: ({onRestore}) => onRestore?.(template),
  };
}

/** The template that has the name now is offered first. */
function binActions({
  template,
  sameName,
  upload,
}: InRecycleBin): ResultAction[] {
  if (!sameName) {
    return [restoreAction('Restore', template)];
  }
  return [
    {
      label: 'Show current',
      run: ({onShowTemplate}) => onShowTemplate?.({template: sameName, upload}),
    },
    restoreAction('Restore old', template),
  ];
}

function retryAction({action, template}: ActionFailed): ResultAction {
  return {
    label: 'Try again',
    templateId: template.id,
    run: ({onDelete, onRestore}) =>
      (action === 'delete' ? onDelete : onRestore)?.(template),
  };
}

function uploadActions(
  message: Exclude<ResultMessage, BinResult>,
): ResultAction[] {
  switch (message.kind) {
    case 'uploadFailed':
      return [recoveryAction(message.recovery)];
    case 'alreadyStored':
      return [
        {
          label: 'Show template',
          run: ({onShowTemplate}) => onShowTemplate?.(message),
        },
      ];
    case 'gone':
      return goneActions(message);
    case 'inRecycleBin':
      return binActions(message);
    case 'uploaded':
    case 'inLibrary':
      break;
  }
  return [];
}

function movedActions(message: BinResult): ResultAction[] {
  if (message.kind === 'binned') {
    const {template} = message;
    return [
      {
        label: 'Undo',
        templateId: template.id,
        run: ({onUndo}) => onUndo?.(template),
      },
    ];
  }
  return message.kind === 'actionFailed' ? [retryAction(message)] : [];
}

export function resultActions(message: ResultMessage): ResultAction[] {
  return isBinResult(message) ? movedActions(message) : uploadActions(message);
}
