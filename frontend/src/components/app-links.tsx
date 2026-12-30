/* Gives Fluent links and buttons typed destinations in the app. */
import {
  Button,
  Link,
  MenuItemLink,
  useMergedRefs,
} from '@fluentui/react-components';
import type {ButtonProps, LinkProps} from '@fluentui/react-components';
import {createLink} from '@tanstack/react-router';
import type {Ref} from 'react';

// Fluent needs callback refs on anchors with React 19.3 types.
interface Anchor {
  ref?: Ref<HTMLAnchorElement>;
}
function LinkAnchor({ref, ...props}: Extract<LinkProps, {as?: 'a'}> & Anchor) {
  return <Link {...props} as="a" ref={useMergedRefs(ref)} />;
}

function ButtonAnchor({
  ref,
  ...props
}: Omit<Extract<ButtonProps, {as: 'a'}>, 'as'> & Anchor) {
  return <Button {...props} as="a" ref={useMergedRefs(ref)} />;
}

export const AppLink = createLink(LinkAnchor);
export const AppButton = createLink(ButtonAnchor);
export const AppMenuItem = createLink(MenuItemLink);
