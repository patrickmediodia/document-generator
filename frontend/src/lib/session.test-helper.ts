/* Answers the session check as one signed-in member, for the tests of the page. */
export const person = {
  name: 'Sam',
  account_tag: 'a'.repeat(64),
  is_administrator: false,
};

export function signedIn(): Response {
  return Response.json({sign_in: true, person});
}
