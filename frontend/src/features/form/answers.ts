/* What the person has put in a form. */

/**
 * The answers by field ID, as the API takes them. A field with nothing in it
 * has no entry, and neither has an unticked checkbox.
 */
export type Answers = Readonly<Record<string, string | boolean>>;
