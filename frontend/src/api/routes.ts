import { getJson, postJson } from './client';
import type { GeneratedRoute, GenerateRoutePayload, Language, RouteItem } from '../types';

export function getRoutes(params: { type?: string; region?: string; lang: Language }): Promise<RouteItem[]> {
  return getJson<RouteItem[]>('/routes', {
    type: params.type,
    region: params.region,
    lang: params.lang,
  });
}

export function getRoute(id: string, lang: Language): Promise<RouteItem> {
  return getJson<RouteItem>(`/routes/${encodeURIComponent(id)}`, { lang });
}

export function generateRoute(payload: GenerateRoutePayload): Promise<GeneratedRoute> {
  return postJson<GeneratedRoute>('/generate-route', payload);
}
