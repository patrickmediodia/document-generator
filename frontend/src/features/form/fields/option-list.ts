/* Gives each option of a list a key, although two can read the same. */
export function keyed(
  options: readonly string[],
): {key: string; option: string}[] {
  return options.map((option, position) => ({
    key: `${position} ${option}`,
    option,
  }));
}
