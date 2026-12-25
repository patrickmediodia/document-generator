/* Finds the option that a typed text means, whatever its capitals. */

/** The option as the list spells it, or undefined if none matches. */
export function listSpelling(
  options: readonly string[],
  text: string,
): string | undefined {
  const lowered = text.toLowerCase();
  return options.includes(text)
    ? text
    : options.find((option) => option.toLowerCase() === lowered);
}
