/* Offers the gallery at an unknown page address. */
import {DocumentDismissRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

import {AppButton} from '@/components/app-links';
import {CenteredState} from '@/components/centered-state';

export function NotFoundPage(): ReactElement {
  return (
    <main>
      <CenteredState
        title="Page not found"
        icon={<DocumentDismissRegular />}
        action={
          <AppButton appearance="primary" to="/">
            Back to templates
          </AppButton>
        }
      >
        Check the address or go back to your templates.
      </CenteredState>
    </main>
  );
}
