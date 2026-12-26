/*
 * Rules for requests to the server.
 *
 * Forbids fetch, WebSocket and other ways to send a request outside lib/, so
 * that every request and its errors are handled in one place.
 */

const requestMessage = 'Send requests through lib/.';
export const requestGlobals = [
  'EventSource',
  'WebSocket',
  'XMLHttpRequest',
  'fetch',
].map((name) => ({name, message: requestMessage}));
export const requestProperties = [
  ...['globalThis', 'self', 'window'].flatMap((object) =>
    requestGlobals.map(({name}) => ({
      object,
      property: name,
      message: requestMessage,
    })),
  ),
  // Any object, so that window.navigator.sendBeacon counts too.
  {property: 'sendBeacon', message: requestMessage},
];
