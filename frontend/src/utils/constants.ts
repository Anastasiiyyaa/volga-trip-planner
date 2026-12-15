import type { RegionId } from '../types';

export const REGIONS: RegionId[] = [
  'tatarstan',
  'astrakhan',
  'samara',
  'saratov',
  'ulyanovsk',
  'penza',
  'volgograd',
  'kalmykia',
];

export const ROUTE_TYPES = ['', 'archaeology', 'religion', 'ethno', 'family', 'walking', 'cycling'] as const;

export const CATEGORIES = [
  { value: '', key: 'all' },
  { value: 'ancient_sites', key: 'ancient_sites' },
  { value: 'kurgans', key: 'kurgans' },
  { value: 'fortresses', key: 'fortresses' },
  { value: 'churches', key: 'churches' },
  { value: 'ethno_centers', key: 'ethno_centers' },
  { value: 'museums', key: 'museums' },
  { value: 'holy_places', key: 'holy_places' },
] as const;

export const PRICE_OPTIONS = [
  { value: '', key: 'any_price' },
  { value: 'free', key: 'free' },
  { value: 'paid', key: 'paid' },
] as const;

export const DURATION_OPTIONS = [
  { value: 'half_day', labelRu: 'Полдня' },
  { value: 'one_day', labelRu: '1 день' },
  { value: 'two_three_days', labelRu: '2-3 дня' },
  { value: 'week', labelRu: 'Неделя' },
] as const;

export const durationLabels: Record<string, Record<string, string>> = {
  ru: { half_day: 'Полдня', one_day: '1 день', two_three_days: '2-3 дня', week: 'Неделя' },
  en: { half_day: 'Half day', one_day: '1 day', two_three_days: '2-3 days', week: 'Week' },
  de: { half_day: 'Halber Tag', one_day: '1 Tag', two_three_days: '2-3 Tage', week: 'Woche' },
};
