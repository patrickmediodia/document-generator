/* Lays out the cards of the templates. */
import type {ReactElement, RefObject} from 'react';
import {useCardStyles} from './card-styles';
import type {TemplateSummary} from '../template-answers';
import {TemplateCard} from './template-card';
import type {CardActions} from './template-card';

/** The card that a message points to. */
export interface MarkedCard {
  id: string | undefined;
  ref: RefObject<HTMLHeadingElement | null>;
}

interface TemplateGridProps extends CardActions {
  templates: TemplateSummary[];
  marked: MarkedCard;
}

export function TemplateGrid({
  templates,
  marked,
  ...actions
}: TemplateGridProps): ReactElement {
  const layout = useCardStyles();

  return (
    <ul role="list" className={layout.grid}>
      {templates.map((template) => (
        <li key={template.id}>
          <TemplateCard
            {...actions}
            template={template}
            markedRef={template.id === marked.id ? marked.ref : undefined}
          />
        </li>
      ))}
    </ul>
  );
}
