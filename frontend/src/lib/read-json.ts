/* Narrows JSON of unknown shape. */

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

export function isCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0;
}

/** Reads every item, or nothing if the value is not a list of good items. */
export function readEach<Item>(
  value: unknown,
  readItem: (item: unknown) => Item | undefined,
): Item[] | undefined {
  if (!Array.isArray(value)) {
    return undefined;
  }
  const items = value.map(readItem).filter((item) => item !== undefined);
  return items.length === value.length ? items : undefined;
}
