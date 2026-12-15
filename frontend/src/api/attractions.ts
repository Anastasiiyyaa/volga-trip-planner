import { getJson } from './client';
import type { Attraction, Language } from '../types';

export function getAttractions(params: {
  region?: string;
  category?: string;
  price?: string;
  lang: Language;
}): Promise<Attraction[]> {
  return getJson<Attraction[]>('/attractions', {
    region: params.region,
    category: params.category,
    price: params.price,
    lang: params.lang,
  });
}

export function getAttraction(id: string, lang: Language): Promise<Attraction> {
  return getJson<Attraction>(`/attractions/${encodeURIComponent(id)}`, { lang });
}
