/* Gives jsdom, which moves nothing, the method that starts a movement. */
if (typeof Element !== 'undefined') {
  Object.assign(Element.prototype, {
    animate: () => ({cancel: () => undefined}),
  });
}
