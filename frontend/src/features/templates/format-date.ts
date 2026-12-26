/* How cards and messages write a date. */
export function formatDate(date: string): string {
  return new Intl.DateTimeFormat(undefined, {dateStyle: 'medium'}).format(
    new Date(date),
  );
}
