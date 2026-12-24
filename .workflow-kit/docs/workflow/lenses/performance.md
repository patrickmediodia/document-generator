# Performance and scalability

Challenge whether expected workloads can exceed acceptable latency,
throughput or resource limits as the system grows.

## Investigate

- Trace affected critical paths and the amount of processing, memory,
  allocation, storage, network and dependency work they require.
- Check changes in cost as data size, request volume or concurrency grows.
  Consider repeated expensive work, unbounded accumulation, contention and
  work that may move onto latency-sensitive paths.
- Compare relevant workloads and existing performance requirements with the
  prior revision under consistent conditions. Follow the
  [performance check guidance](../testing.md#performance).

## Evidence

Identify the affected operation, representative workload, budget or baseline,
and observed or estimated resource cost. Report measurement conditions and
limits. Flag gaps when performance claims lack applicable measurements.
