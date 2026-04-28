import { apiRequest } from './client';
import type { DocumentItem, DocumentListResponse } from '../types/document';

export async function fetchDocuments(): Promise<DocumentItem[]> {
  const response = await apiRequest<DocumentListResponse>('/api/documents');
  return response.documents;
}

export async function uploadDocument(file: File): Promise<DocumentItem> {
  const formData = new FormData();
  formData.append('file', file);

  return apiRequest<DocumentItem>('/api/documents/upload', {
    method: 'POST',
    body: formData,
  });
}
