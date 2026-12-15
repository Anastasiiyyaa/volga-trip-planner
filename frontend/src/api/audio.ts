import { postJson } from './client';
import type { AudioResponse, Language } from '../types';

export function createAudio(text: string, lang: Language): Promise<AudioResponse> {
  return postJson<AudioResponse>('/audio', { text, lang });
}
