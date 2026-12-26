/* Brings templates back from the recycle bin, and says how that went. */
import type {TemplateName} from '@/lib/template-name';

import {failureMessage} from '../results/failure-message';
import type {ResultMessage} from '../results/result-message';
import type {TemplateDetails} from '../template-answers';
import {restoreTemplate} from '../templates-api';
import {usePending} from '../use-pending';

interface RestoreOptions {
  onRestored: (details: TemplateDetails, asked: TemplateName) => void;
  /** It was deleted for good meanwhile. */
  onPurged: (templateId: string) => void;
  /** What became of the template is not known. */
  onFailed: () => void;
  show: (message: ResultMessage) => void;
}

interface Restore {
  restoring: ReadonlySet<string>;
  restore: (template: TemplateName) => void;
}

export function useRestore({
  onRestored,
  onPurged,
  onFailed,
  show,
}: RestoreOptions): Restore {
  const {pending, run} = usePending();

  async function send(template: TemplateName, signal: AbortSignal) {
    const result = await restoreTemplate(template.id, signal);
    if (result.kind === 'cancelled') {
      return;
    }
    if (result.kind === 'ok') {
      onRestored(result.data, template);
      const {name} = result.data.summary;
      const templateId = template.id;
      show({kind: 'restored', templateId, oldName: template.name, name});
    } else if (
      result.kind === 'refused' &&
      result.code === 'template_not_found'
    ) {
      onPurged(template.id);
      show({kind: 'purged', name: template.name});
    } else {
      show(failureMessage('restore', template, result));
      onFailed();
    }
  }

  return {
    restoring: pending,
    restore: (template) =>
      run(template.id, async (signal) => send(template, signal)),
  };
}
