import type {ReactElement} from 'react';
import {useCardStyles} from './card-styles';
import type {TemplateSummary} from '../template-answers';
import {TemplateCard} from './template-card';

interface TemplateGridProps {
  templates: TemplateSummary[];
  onDelete: (template: TemplateSummary) => void;
}

export function TemplateGrid({
  templates,
  onDelete,
}: TemplateGridProps): ReactElement {
  const layout = useCardStyles();

  return (
    <ul role="list" className={layout.grid}>
      {templates.map((template) => (
        <li key={template.id}>
          <TemplateCard template={template} onDelete={onDelete} />
        </li>
      ))}
    </ul>
  );
}
