import { getJson } from './client';
import type { Language, RegionDetail } from '../types';

export function getRegionDetail(id: string, lang: Language): Promise<RegionDetail> {
  return getJson<RegionDetail>(`/regions/${encodeURIComponent(id)}`, { lang });
}
