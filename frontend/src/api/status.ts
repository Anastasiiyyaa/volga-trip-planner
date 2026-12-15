import { getJson } from './client';

export function getStatus(): Promise<{ status: string }> {
  return getJson<{ status: string }>('/status');
}
