/* Counts transport misses against all scheduled pauses. */
interface Receipt {
  elapsed: number;
  result: string;
}
export function receipts(
  samples: Receipt[],
  scheduled: number,
): {within: number; missed: number; missing: number; errors: string[]} {
  const within = samples.filter(
    (sample) => sample.result === 'pdf' && sample.elapsed <= 3000,
  ).length;
  return {
    within,
    missed: scheduled - within,
    missing: scheduled - samples.length,
    errors: samples
      .filter((sample) => sample.result !== 'pdf')
      .map((sample) => sample.result),
  };
}
