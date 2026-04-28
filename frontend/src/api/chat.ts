import { apiRequest } from './client';
import type { ChatQueryRequest, ChatQueryResponse } from '../types/chat';

export async function sendChatQuery(payload: ChatQueryRequest): Promise<ChatQueryResponse> {
  return apiRequest<ChatQueryResponse>('/api/chat/query', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  });
}
