/* One template's form in the drawer, or why there is none. */
import {useRef} from 'react';
import type {ReactElement} from 'react';

import type {Draft} from './answers';
import {
  FormLoading,
  LoadFailed,
  StateFrame,
  TemplateNotFound,
} from './form-states';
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
  const headingRef = useRef<HTMLHeadingElement>(null);

  if (loading.status === 'ready') {
    return (
      <TemplateForm
        {...drafts}
        templateId={templateId}
        template={loading.template}
      />
    );
  }
  return (
    <StateFrame headingRef={headingRef}>
      {loading.status === 'loading' && <FormLoading />}
      {loading.status === 'failed' && (
        <LoadFailed
          reason={loading.reason}
          onRetry={() => {
            // This button goes away, so focus cannot stay on it.
            headingRef.current?.focus();
            retry();
          }}
        />
      )}
      {loading.status === 'notFound' && <TemplateNotFound />}
    </StateFrame>
  );
}
