/* Starts the list shared by the gallery and every form. */
import {noop} from '@tanstack/react-query';
import {createFileRoute} from '@tanstack/react-router';

import {GalleryWithForm} from '@/app/gallery-with-form';
import {galleryQuery} from '@/features/templates/template-lists';

export const Route = createFileRoute('/_library')({
  loader: ({context, cause}) => {
    if (cause === 'enter') {
      void context.queryClient.query(galleryQuery).catch(noop);
    }
  },
  component: GalleryWithForm,
});
