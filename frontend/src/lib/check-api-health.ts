import type {paths} from '@/api-types';

type HealthResponse =
  paths['/api/health']['get']['responses'][200]['content']['application/json'];

const healthyResponse: HealthResponse = {status: 'ok'};

/** Resolves when the API reports that it is healthy, and rejects otherwise. */
export async function checkApiHealth(signal: AbortSignal): Promise<void> {
  const response = await fetch('/api/health', {signal});
  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}.`);
  }

  const data: unknown = await response.json();
  if (
    typeof data !== 'object' ||
    data === null ||
    !('status' in data) ||
    data.status !== healthyResponse.status
  ) {
    throw new Error('Unexpected health check response.');
  }
}
