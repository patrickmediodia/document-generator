/* Lays out the cards of the templates. */
import type {ReactElement} from 'react';
import {useCardStyles} from './card-styles';
import {useFingerprint} from './use-fingerprint';
import {TemplateCard} from './template-card';
import type {TemplateResults} from './template-controls';

export function TemplateGrid({
  templates,
  ...actions
}: TemplateResults): ReactElement {
  const panel = useFingerprint();
  const layout = useCardStyles();
  if (
    panel.selection &&
    !templates.some(({id}) => id === panel.selection?.id)
  ) {
    panel.setSelection(undefined);
  }

  return (
    <ul role="list" className={layout.grid}>
      {templates.map((template) => (
        <li key={template.id}>
          <TemplateCard
            panel={panel}
            {...actions}
            template={template}
            onPreview={(selected) => {
              panel.setSelection(undefined);
              actions.onPreview(selected);
            }}
          />
        </li>
      ))}
    </ul>
  );
}
