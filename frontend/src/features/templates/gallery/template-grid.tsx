/* Lays out the cards of the templates. */
import type {ReactElement} from 'react';
import {useCardStyles} from './card-styles';
import {TemplateCard} from './template-card';
import type {TemplateResults} from './template-controls';

export function TemplateGrid({
  templates,
  ...actions
}: TemplateResults): ReactElement {
  const layout = useCardStyles();

  return (
    <ul role="list" className={layout.grid}>
      {templates.map((template) => (
        <li key={template.id}>
          <TemplateCard {...actions} template={template} />
        </li>
      ))}
    </ul>
  );
}
