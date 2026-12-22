import {useEffect, useState} from 'react';

import type {paths} from '@/api-types';
import {Card, CardContent, CardHeader, CardTitle} from '@/components/ui/card';

type ApiStatus = 'checking' | 'connected' | 'unavailable';
type HealthResponse =
  paths['/api/health']['get']['responses'][200]['content']['application/json'];

const healthyResponse: HealthResponse = {status: 'ok'};

const statusMessages: Record<ApiStatus, string> = {
  checking: 'Checking the API connection…',
  connected: 'API connected.',
  unavailable: 'API unavailable. Start the backend and reload this page.',
};

export function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking');

  useEffect(() => {
    const controller = new AbortController();

    async function checkApi() {
      try {
        const response = await fetch('/api/health', {
          signal: controller.signal,
        });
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
      } catch {
        if (!controller.signal.aborted) {
          setApiStatus('unavailable');
        }
        return;
      }

      if (!controller.signal.aborted) {
        setApiStatus('connected');
      }
    }

    void checkApi();
    return () => controller.abort();
  }, []);

  return (
    <main className="mx-auto w-full max-w-2xl px-6 py-12 sm:py-20">
      <Card>
        <CardHeader>
          <CardTitle>
            <h1 className="text-2xl tracking-tight sm:text-3xl">
              Documents Generator
            </h1>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground" role="status">
            {statusMessages[apiStatus]}
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
