export interface Citation {
  filename: string;
  chunk_id: string;
  document_id: string;
  page_number: number | null;
  chunk_index: number;
}

export interface SupportingChunk {
  source_label: string;
  filename: string;
  chunk_id: string;
  document_id: string;
  page_number: number | null;
  chunk_index: number;
  score: number;
  text: string;
}

export interface ChatMessageResponse {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

export interface ChatQueryRequest {
  session_id: string;
  question: string;
  document_ids: string[];
  top_k?: number;
}

export interface ChatQueryResponse {
  answer: string;
  citations: Citation[];
  supporting_chunks: SupportingChunk[];
  retrieved_count: number;
  message: ChatMessageResponse;
}

export interface UIMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt?: string;
  citations?: Citation[];
  supportingChunks?: SupportingChunk[];
  retrievedCount?: number;
}
