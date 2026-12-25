import {useState} from 'react';

import {useRequestSignal} from '@/components/use-request-signal';

import {deleteTemplate} from '../templates-api';

interface Deletion {
  isDeleting: boolean;
  /** Why the last attempt failed. */
  failure: string | undefined;
  confirm: () => void;
}

export function useDelete(templateId: string, onDeleted: () => void): Deletion {
  const [isDeleting, setIsDeleting] = useState(false);
  const [failure, setFailure] = useState<string>();
  const {newSignal} = useRequestSignal();

  async function send() {
    setIsDeleting(true);
    setFailure(undefined);

    const result = await deleteTemplate(templateId, newSignal());
    if (result.kind === 'cancelled') {
      return;
    }
    // Someone else may have deleted it, which is what was wanted.
    if (
      result.kind === 'ok' ||
      (result.kind === 'refused' && result.code === 'template_not_found')
    ) {
      onDeleted();
      return;
    }
    setIsDeleting(false);
    setFailure(
      result.kind === 'refused'
        ? result.message
        : "The app didn't respond. Try again.",
    );
  }

  return {
    isDeleting,
    failure,
    confirm() {
      void send();
    },
  };
}
