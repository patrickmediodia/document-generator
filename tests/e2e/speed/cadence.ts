/* Schedules synthetic edits from the beginning of a run in milliseconds. */
export const interval = 6000;

export function edits(count: number, editor: number): number[] {
  const times = Array.from(
    {length: 5},
    (_, round) => interval * round + (interval * editor) / count,
  );
  if (count === 50) {
    times.push(6 * interval);
  }
  return times;
}
