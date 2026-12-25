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
  /** The templates whose forms have answers that are not downloaded. */
  unfinished: ReadonlySet<string>;
}

export function TemplateGrid({
  templates,
  marked,
  unfinished,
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
            isUnfinished={unfinished.has(template.id)}
            markedRef={template.id === marked.id ? marked.ref : undefined}
          />
        </li>
      ))}
    </ul>
  );
}
