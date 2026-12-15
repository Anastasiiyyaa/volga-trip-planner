import { postJson } from './client';
import type { Attraction, NearbyRequest } from '../types';

export function getNearby(payload: NearbyRequest): Promise<Attraction[]> {
  return postJson<Attraction[]>('/nearby', payload);
}
