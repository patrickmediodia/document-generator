/* Moves templates to the recycle bin, and says how that went. */
import type {TemplateName} from '@/lib/template-name';

import {failureMessage} from '../results/failure-message';
import type {ResultMessage} from '../results/result-message';
import {deleteTemplate} from '../templates-api';
import {usePending} from '../use-pending';

interface DeleteOptions {
  onDeleted: (templateId: string) => void;
  /** What became of the template is not known. */
  onFailed: () => void;
  show: (message: ResultMessage) => void;
}

interface Delete {
  deleting: ReadonlySet<string>;
  delete: (template: TemplateName) => void;
}

export function useDelete({onDeleted, onFailed, show}: DeleteOptions): Delete {
  const {pending, run} = usePending();

  async function send(template: TemplateName, signal: AbortSignal) {
    const result = await deleteTemplate(template.id, signal);
    if (result.kind === 'cancelled') {
      return;
    }
    if (result.kind === 'ok') {
      onDeleted(template.id);
      show({kind: 'binned', template});
    } else if (
      result.kind === 'refused' &&
      result.code === 'template_not_found'
    ) {
      onDeleted(template.id);
      show({kind: 'purged', name: template.name});
    } else {
      show(failureMessage('delete', template, result));
      onFailed();
    }
  }

  return {
    deleting: pending,
    delete: (template) =>
      run(template.id, async (signal) => send(template, signal)),
  };
}
