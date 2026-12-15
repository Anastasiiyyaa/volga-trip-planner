import { getJson } from './client';
import type { Civilization, Language } from '../types';

export function getCivilizations(lang: Language): Promise<Civilization[]> {
  return getJson<Civilization[]>('/civilizations', { lang });
}

export function getCivilization(id: string, lang: Language): Promise<Civilization> {
  return getJson<Civilization>(`/civilizations/${encodeURIComponent(id)}`, { lang });
}
