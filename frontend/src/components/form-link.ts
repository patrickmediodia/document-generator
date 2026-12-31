/* Opens a template's form over the current gallery. */
import {useNavigate} from '@tanstack/react-router';

interface FormLink {
  to: '/templates/$templateId';
  params: {templateId: string};
  state: {fromGallery: true};
  resetScroll: false;
}

export function formLink(templateId: string): FormLink {
  return {
    to: '/templates/$templateId',
    params: {templateId},
    state: {fromGallery: true},
    resetScroll: false,
  };
}

export function useOpenForm(templateId: string): () => void {
  const navigate = useNavigate();
  return () => {
    void navigate(formLink(templateId));
  };
}
