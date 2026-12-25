/*
 * Shows the page that the address asks for, and joins the gallery to the forms'
 * answers, which outlive both pages.
 */
import type {ReactElement} from 'react';

import {useDrafts} from '@/features/form/use-drafts';
import {useLeaveWarning} from '@/features/form/use-leave-warning';
import {GalleryPage} from '@/features/templates/gallery-page';

import {LazyFormPage} from './lazy-form-page';
import {usePageAddress} from './use-page-address';

export function Pages(): ReactElement {
  const {openId, leftId} = usePageAddress();
  const {draftOf, unfinished, actions} = useDrafts();
  useLeaveWarning(unfinished.size > 0);

  if (openId === undefined) {
    return (
      <GalleryPage
        unfinished={unfinished}
        returnedFrom={leftId}
        onRemoved={actions.discard}
      />
    );
  }
  // A new page for every template, so that nothing of another one stays.
  return (
    <LazyFormPage
      key={openId}
      templateId={openId}
      draft={draftOf(openId)}
      actions={actions}
    />
  );
}
