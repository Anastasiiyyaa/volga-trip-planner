import { getJson, postFormData } from './client';
import type { CommentItem, CommentTargetType } from '../types';

export function getComments(type: CommentTargetType, id: string): Promise<CommentItem[]> {
  return getJson<CommentItem[]>('/comments', { type, id });
}

export function addComment(formData: FormData): Promise<{ success?: boolean; error?: string }> {
  return postFormData<{ success?: boolean; error?: string }>('/comments', formData);
}
