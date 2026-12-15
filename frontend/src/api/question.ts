import { postJson } from './client';
import type { Language, QuestionResponse, RatingPayload } from '../types';

export function askQuestion(question: string, lang: Language): Promise<QuestionResponse> {
  return postJson<QuestionResponse>('/question', { question, lang });
}

export function rateAnswer(payload: RatingPayload): Promise<{ success?: boolean; error?: string }> {
  return postJson<{ success?: boolean; error?: string }>('/rate-answer', payload);
}
