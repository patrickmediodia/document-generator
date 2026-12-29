/* One template's form in the drawer, or why there is none. */
import {useState} from 'react';
import type {ReactElement} from 'react';

import {TemplateInBin, TemplatePurged} from './template-in-bin';
import type {Closing} from './close-question';
import {FormLoading, LoadFailed, TemplateNotFound} from './form-states';
import {TemplateForm} from './template-form';
import {useFormTemplate} from './use-form-template';
import type {BinOutcome} from './use-restore-template';

interface FormPageProps {
  templateId: string;
  closing: Closing;
}

export function FormPage({templateId, closing}: FormPageProps): ReactElement {
  const {loading, retry} = useFormTemplate(templateId);
  // What a restore from here has to say over the form that it brings.
  const [restored, setRestored] = useState<BinOutcome>();
  switch (loading.status) {
    case 'ready':
      return (
        <TemplateForm
          closing={closing}
          templateId={templateId}
          template={loading.template}
          restored={restored}
        />
      );
    // Each state is its own component, so a new one takes focus anew.
    case 'failed':
      return <LoadFailed reason={loading.reason} onRetry={retry} />;
    case 'binned':
      return (
        <TemplateInBin
          templateId={templateId}
          sameName={loading.sameName}
          onRestored={(outcome) => {
            setRestored(outcome);
            retry();
          }}
        />
      );
    case 'purged':
      return <TemplatePurged />;
    case 'notFound':
      return <TemplateNotFound />;
    case 'loading':
      return <FormLoading />;
  }
}
