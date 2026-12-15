export type Language = 'ru' | 'en' | 'de';

export interface Attraction {
  id: string;
  name: string;
  description?: string;
  region?: string;
  category?: string;
  era?: string;
  working_hours?: string;
  price_text?: string;
  contacts?: string;
  coordinates?: string;
  photo?: string;
  video?: string;
  audio_guide?: string;
  distance?: number;
}

export interface RoutePoint {
  id: string;
  name: string;
  description?: string;
}

export interface RouteItem {
  id: string;
  name: string;
  description?: string;
  region?: string;
  type?: string;
  duration?: string;
  duration_text?: string;
  distance?: string;
  difficulty?: string;
  transport?: string;
  points?: string;
  attraction_ids?: string;
  photo?: string;
  audio_guide?: string;
}

export interface GeneratedRoute {
  id?: string;
  name: string;
  description: string;
  duration: string;
  type: string;
  points: RoutePoint[];
}

export interface Civilization {
  id: string;
  name: string;
  period?: string;
  description?: string;
  territory?: string;
  key_sites?: string;
  sources?: string;
  literature?: string;
  photo?: string;
}

export interface RegionDetail {
  id?: string;
  name?: string;
  description?: string;
  video?: string;
  gallery?: string[];
  capital?: string;
  population?: string;
  geography?: string;
  climate?: string;
  history?: string;
}

export interface CommentItem {
  id?: string;
  author: string;
  text: string;
  timestamp: string;
  photo?: string;
}

export interface RatingPayload {
  question: string;
  answer: string;
  relevance: number;
  accuracy: number;
  completeness: number;
  clarity: number;
  usefulness: number;
  user_id: string;
}

export interface QuestionResponse {
  answer?: string;
  error?: string;
}

export interface AudioResponse {
  audio_url?: string;
  error?: string;
}

export interface NearbyRequest {
  latitude: number;
  longitude: number;
  lang: Language;
}

export interface GenerateRoutePayload {
  region: string;
  type: string;
  duration: string;
  lang: Language;
}

export type RegionId =
  | 'tatarstan'
  | 'astrakhan'
  | 'samara'
  | 'saratov'
  | 'ulyanovsk'
  | 'penza'
  | 'volgograd'
  | 'kalmykia';

export type CommentTargetType = 'attraction' | 'route';
