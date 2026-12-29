/* Chooses how to display the current template results. */
import {
  Menu,
  MenuButton,
  MenuItemRadio,
  MenuList,
  MenuPopover,
  MenuTrigger,
} from '@fluentui/react-components';
import {GridRegular, TableRegular} from '@fluentui/react-icons';
import type {ReactElement} from 'react';

import {useGallerySession} from '../gallery-context';

const icons = {Gallery: <GridRegular />, Table: <TableRegular />};

export function TemplateView(): ReactElement {
  const {view, setView} = useGallerySession();
  return (
    <Menu
      checkedValues={{view: [view]}}
      hasCheckmarks
      hasIcons
      positioning={{position: 'below', align: 'end'}}
    >
      <MenuTrigger disableButtonEnhancement>
        <MenuButton
          appearance="subtle"
          aria-label={`View, ${view}`}
          icon={icons[view]}
        >
          View
        </MenuButton>
      </MenuTrigger>
      <MenuPopover>
        {/* Override Fluent’s default label from the trigger, which includes the selected name. */}
        <MenuList aria-label="Template view" aria-labelledby={undefined}>
          {(['Gallery', 'Table'] as const).map((name) => (
            <MenuItemRadio
              key={name}
              name="view"
              value={name}
              icon={icons[name]}
              onClick={() => setView(name)}
            >
              {name}
            </MenuItemRadio>
          ))}
        </MenuList>
      </MenuPopover>
    </Menu>
  );
}
