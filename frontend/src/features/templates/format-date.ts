/* How cards and messages write a date. */
export function createDateFormatter(): Intl.DateTimeFormat {
  return new Intl.DateTimeFormat(undefined, {dateStyle: 'medium'});
}

export function formatDate(
  date: string,
  formatter = createDateFormatter(),
): string {
  return formatter.format(new Date(date));
}
