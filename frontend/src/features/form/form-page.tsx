/* The page of one template: its form, or why there is none. */
import {useEffect, useRef} from 'react';
import type {ReactElement} from 'react';

import type {Draft} from './answers';
import {FormFrame} from './form-frame';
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
  const backRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    // Some browsers answer with a promise, which an effect must not return.
    window.scrollTo(0, 0);
  }, []);

  return (
    <FormFrame backRef={backRef}>
      {loading.status === 'loading' && <FormLoading />}
      {loading.status === 'failed' && (
        <LoadFailed
          reason={loading.reason}
          onRetry={() => {
            // This button goes away, so focus cannot stay on it.
            backRef.current?.focus();
            retry();
          }}
        />
      )}
      {loading.status === 'notFound' && <TemplateNotFound />}
      {loading.status === 'ready' && (
        <TemplateForm
          {...drafts}
          templateId={templateId}
          template={loading.template}
        />
      )}
    </FormFrame>
  );
}
