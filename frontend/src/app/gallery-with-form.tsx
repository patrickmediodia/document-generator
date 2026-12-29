/* Keeps the last form in the drawer until it has slid away. */
import {useQueryClient} from '@tanstack/react-query';
import {useMatch, useRouter} from '@tanstack/react-router';
import {useEffect, useState} from 'react';
import type {ReactElement} from 'react';

import {formTemplateQuery} from '@/features/form/form-template-query';
import {GalleryPage} from '@/features/templates/gallery/gallery-page';

import {FormDrawer} from './form-drawer';
import {LazyFormPage} from './lazy-form-page';
import {useCloseForm} from './use-close-form';
import {usePageRestore} from './use-page-restore';

export function GalleryWithForm(): ReactElement {
  const openId = useMatch({
    from: '/_library/templates/$templateId',
    shouldThrow: false,
    select: (match) => match.params.templateId,
  });

  const {history} = useRouter();
  const client = useQueryClient();
  const [visit, setVisit] = useState(0);
  const {close, closing} = useCloseForm(openId !== undefined, visit);
  // Back and Forward can both arrive before React draws the gallery.
  useEffect(() => {
    let previous = history.location.pathname;
    return history.subscribe(({location: {pathname}}) => {
      if (previous !== pathname && pathname !== '/') {
        setVisit((count) => count + 1);
      }
      previous = pathname;
    });
  }, [history]);
  usePageRestore(() => {
    closing.onStay();
    if (openId !== undefined) {
      client.removeQueries({queryKey: formTemplateQuery(openId).queryKey});
      setVisit((count) => count + 1);
    }
  });

  const [drawn, setDrawn] = useState(openId);
  if (openId !== undefined && openId !== drawn) {
    setDrawn(openId);
  }
  const [leftId, setLeftId] = useState<string>();
  return (
    <>
      <GalleryPage isShown={drawn === undefined} returnedFrom={leftId} />
      <FormDrawer
        isOpen={openId !== undefined}
        onClose={close}
        onGone={() => {
          setLeftId(drawn);
          setDrawn(undefined);
        }}
      >
        {drawn !== undefined && (
          <LazyFormPage
            key={`${drawn} ${visit}`}
            templateId={drawn}
            closing={closing}
          />
        )}
      </FormDrawer>
    </>
  );
}
