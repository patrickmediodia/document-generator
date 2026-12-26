/* Keeps a name from reordering the words of the sentence that it is in. */

// Direction marks, and the blocks of the scripts written from right to left.
const reorders =
  /[\p{Bidi_Control}\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFE\u{10800}-\u{10FFF}\u{1E800}-\u{1EFFF}]/u;
// What would end the isolation from inside.
const endsIsolation = /[\u2029\u2066-\u2069]/gu;

/**
 * The name between isolate characters, if anything in it can change the
 * direction of text. Other names stay as they are.
 */
export function isolated(name: string): string {
  return reorders.test(name)
    ? `\u2068${name.replace(endsIsolation, '')}\u2069`
    : name;
}
