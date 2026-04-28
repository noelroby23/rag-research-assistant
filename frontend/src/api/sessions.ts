import { apiRequest } from './client';
import type { SessionItem, SessionListResponse, SessionMessagesResponse } from '../types/session';

export async function fetchSessions(): Promise<SessionItem[]> {
  const response = await apiRequest<SessionListResponse>('/api/sessions');
  return response.sessions;
}

export async function createSession(title?: string): Promise<SessionItem> {
  return apiRequest<SessionItem>('/api/sessions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ title: title?.trim() || null }),
  });
}

export async function fetchSessionMessages(sessionId: string): Promise<SessionMessagesResponse> {
  return apiRequest<SessionMessagesResponse>(`/api/sessions/${sessionId}/messages`);
}
