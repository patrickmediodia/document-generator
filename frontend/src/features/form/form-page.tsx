/* The page of one template: its form, or why there is none. */
import {useEffect, useRef} from 'react';
import type {ReactElement} from 'react';

import {Column} from './column';
import {FormFrame} from './form-frame';
import {FormHeader} from './form-header';
import {FormLoading, LoadFailed, TemplateNotFound} from './form-states';
import {useFormTemplate} from './use-form-template';

interface FormPageProps {
  templateId: string;
}

export function FormPage({templateId}: FormPageProps): ReactElement {
  const {loading, retry} = useFormTemplate(templateId);
  const backRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => window.scrollTo(0, 0), []);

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
        <Column>
          <FormHeader name={loading.template.name} />
        </Column>
      )}
    </FormFrame>
  );
}
