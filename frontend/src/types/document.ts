export type DocumentStatus = 'uploaded' | 'processing' | 'ready' | 'failed';

export interface DocumentItem {
  id: string;
  filename: string;
  original_name: string;
  file_type: string;
  mime_type: string | null;
  file_size: number;
  storage_path: string;
  status: DocumentStatus;
  error_message: string | null;
  page_count: number | null;
  created_at: string;
  updated_at: string | null;
}

export interface DocumentListResponse {
  documents: DocumentItem[];
}
