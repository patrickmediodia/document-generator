import type {ReactElement} from 'react';
import {Caption1, makeStyles, tokens} from '@fluentui/react-components';
import {useRef, useState} from 'react';

import {belowLarge, belowSmall} from '@/components/breakpoints';

import {GalleryToolbar} from './gallery-toolbar';
import {countTemplates, searchTemplates} from './search-templates';
import {TemplateCollection} from './template-collection';
import {TemplateSearch} from './template-search';
import {useTemplateList} from './use-template-list';

const useStyles = makeStyles({
  page: {
    boxSizing: 'border-box',
    // 1280 px of content between the side paddings.
    maxWidth: '1344px',
    width: '100%',
    marginInline: 'auto',
    flexGrow: 1,
    display: 'flex',
    flexDirection: 'column',
    rowGap: tokens.spacingVerticalL,
    paddingInline: tokens.spacingHorizontalXXXL,
    paddingBlock: tokens.spacingVerticalXXL,
    [belowLarge]: {paddingInline: tokens.spacingHorizontalXXL},
    [belowSmall]: {
      paddingInline: tokens.spacingHorizontalL,
      paddingBlock: tokens.spacingVerticalL,
    },
  },
  count: {color: tokens.colorNeutralForeground3},
});

export function GalleryPage(): ReactElement {
  const styles = useStyles();
  const {list, reload} = useTemplateList();
  const [search, setSearch] = useState('');
  const headingRef = useRef<HTMLHeadingElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);

  const templates = list.status === 'ready' ? list.templates : [];
  const matches = searchTemplates(templates, search);
  const hasTemplates = templates.length > 0;

  function retry() {
    headingRef.current?.focus();
    reload();
  }

  function clearSearch() {
    setSearch('');
    searchRef.current?.focus();
  }

  return (
    <main className={styles.page}>
      <GalleryToolbar
        headingRef={headingRef}
        uploadDisabled={list.status !== 'ready'}
      >
        {hasTemplates && (
          <TemplateSearch ref={searchRef} value={search} onChange={setSearch} />
        )}
      </GalleryToolbar>
      {/* Stays on the page, so that a changed count is announced. */}
      <Caption1 role="status" className={styles.count}>
        {hasTemplates &&
          countTemplates(matches.length, templates.length, search)}
      </Caption1>
      <TemplateCollection
        list={list}
        matches={matches}
        search={search}
        onClearSearch={clearSearch}
        onRetry={retry}
        onDelete={() => undefined}
      />
    </main>
  );
}
