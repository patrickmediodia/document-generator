/* The templates, or why none are shown. */
import type {ReactElement} from 'react';
import {LoadingTemplates} from './loading-templates';
import type {TemplateSummary} from '../template-answers';
import type {TemplateResults} from './template-controls';
import {TemplateGrid} from './template-grid';
import {TemplateTable} from './template-table';
import type {View} from '../gallery-context';
import {EmptyLibrary, LoadFailed, NoMatches} from './template-states';
import type {ListState} from '../use-server-list';

interface TemplateCollectionProps extends Omit<TemplateResults, 'templates'> {
  view: View;
  list: ListState<TemplateSummary>;
  /** The templates that match the search. */
  matches: TemplateSummary[];
  search: string;
  onClearSearch: () => void;
  onRetry: () => void;
}

/** Shows the templates, or why there are none to show. */
export function TemplateCollection({
  view,
  list,
  matches,
  search,
  onClearSearch,
  onRetry,
  ...actions
}: TemplateCollectionProps): ReactElement {
  if (list.status === 'loading') {
    return <LoadingTemplates view={view} />;
  }
  if (list.status === 'failed') {
    return <LoadFailed reason={list.reason} onRetry={onRetry} />;
  }
  if (list.templates.length === 0) {
    return <EmptyLibrary />;
  }
  const isNoMatch = matches.length === 0;
  const noMatches = <NoMatches search={search} onClear={onClearSearch} />;
  if (view === 'Table') {
    return isNoMatch ? (
      noMatches
    ) : (
      <TemplateTable {...actions} templates={matches} />
    );
  }
  return (
    <>
      {isNoMatch && noMatches}
      <TemplateGrid {...actions} templates={list.templates} matches={matches} />
    </>
  );
}
