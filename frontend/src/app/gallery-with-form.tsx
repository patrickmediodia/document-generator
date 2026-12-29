/* Keeps the last form in the drawer until it has slid away. */
import {useMatch, useRouter} from '@tanstack/react-router';
import {useQueryClient} from '@tanstack/react-query';
import {formTemplateQuery} from '@/features/form/form-template-query';
import {useCallback, useRef, useState} from 'react';
import type {ReactElement} from 'react';

import {useLeaveWarning} from '@/features/form/use-leave-warning';

import {FormDrawer} from './form-drawer';

import {GalleryPage} from '@/features/templates/gallery-page';

import {LazyFormPage} from './lazy-form-page';

import {usePageRestore} from './use-page-restore';

export function GalleryWithForm(): ReactElement {
  // Whether closing the form would lose something, which the form answers.
  const checkRef = useRef<() => boolean>(null);
  const hasSomethingToLose = useCallback(
    () => checkRef.current?.() === true,
    [],
  );
  const openId = useMatch({
    from: '/_library/templates/$templateId',
    shouldThrow: false,
    select: (match) => match.params.templateId,
  });
  const router = useRouter();
  const client = useQueryClient();
  const [isAsking, setAsking] = useState(false);
  const stay = () => setAsking(false);
  function leave() {
    stay();
    if (router.state.location.state.fromGallery) {
      router.history.back();
    } else {
      void router.navigate({to: '/', replace: true, resetScroll: false});
    }
  }
  const close = () => (hasSomethingToLose() ? setAsking(true) : leave());
  useLeaveWarning(openId !== undefined, hasSomethingToLose);
  const [visit, setVisit] = useState(0);
  usePageRestore(() => {
    stay();
    if (openId) {
      client.removeQueries({queryKey: formTemplateQuery(openId).queryKey});
      setVisit((count) => count + 1);
    }
  });
  const [drawn, setDrawn] = useState(openId);
  if (openId !== undefined && openId !== drawn) setDrawn(openId);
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
        {/* A new form for every opening, so nothing of another one stays. */}
        {drawn !== undefined && (
          <LazyFormPage
            key={`${drawn} ${visit}`}
            templateId={drawn}
            closing={{
              isAsked: isAsking,
              onStay: stay,
              onDiscard: leave,
              checkRef,
            }}
          />
        )}
      </FormDrawer>
    </>
  );
}
