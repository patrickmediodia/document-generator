/* One template's form in the drawer, or why there is none. */
import type {ReactElement} from 'react';

import type {Draft} from './answers';
import {FormLoading, LoadFailed, TemplateNotFound} from './form-states';
import {TemplateForm} from './template-form';
import type {DraftActions} from './use-drafts';
import {useFormTemplate} from './use-form-template';

interface FormPageProps {
  templateId: string;
  draft: Draft;
  actions: DraftActions;
}

export function FormPage({templateId, ...drafts}: FormPageProps): ReactElement {
  const {loading, retry} = useFormTemplate(templateId);
  if (loading.status === 'ready') {
    return (
      <TemplateForm
        {...drafts}
        templateId={templateId}
        template={loading.template}
      />
    );
  }
  // Each state is its own component, so a new one takes focus anew.
  if (loading.status === 'failed') {
    return <LoadFailed reason={loading.reason} onRetry={retry} />;
  }
  return loading.status === 'notFound' ? <TemplateNotFound /> : <FormLoading />;
}
