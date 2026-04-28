export interface SessionItem {
  id: string;
  title: string;
  created_at: string;
  updated_at: string | null;
}

export interface SessionListResponse {
  sessions: SessionItem[];
}

export interface SessionMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

export interface SessionMessagesResponse {
  session_id: string;
  messages: SessionMessage[];
}
