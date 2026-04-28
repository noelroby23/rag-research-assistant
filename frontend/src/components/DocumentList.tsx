import type { DocumentItem } from '../types/document';

interface DocumentListProps {
  documents: DocumentItem[];
  selectedDocumentIds: string[];
  isLoading: boolean;
  onToggleDocument: (documentId: string) => void;
}

function formatStatus(status: DocumentItem['status']) {
  return status.charAt(0).toUpperCase() + status.slice(1);
}

export function DocumentList({
  documents,
  selectedDocumentIds,
  isLoading,
  onToggleDocument,
}: DocumentListProps) {
  const readyDocuments = documents.filter((document) => document.status === 'ready');
  const selectedReadyDocuments = readyDocuments.filter((document) => selectedDocumentIds.includes(document.id));

  return (
    <section className="panel document-panel">
      <div className="panel-header">
        <div>
          <h2>Documents</h2>
          <p>Select documents to narrow the query context.</p>
        </div>
      </div>
      <div className="selection-summary">
        {selectedReadyDocuments.length > 0 ? (
          <>
            <strong>Query scope:</strong> {selectedReadyDocuments.length} selected document{selectedReadyDocuments.length === 1 ? '' : 's'}.
          </>
        ) : (
          <>
            <strong>Query scope:</strong> all ready documents will be searched.
          </>
        )}
      </div>
      {isLoading ? <p className="helper-text">Loading documents...</p> : null}
      {!isLoading && documents.length === 0 ? (
        <div className="empty-state compact-empty-state">
          <strong>No documents uploaded yet</strong>
          <p>Upload a PDF, DOCX, TXT, or Markdown file to build your research context.</p>
        </div>
      ) : null}
      <div className="document-list">
        {documents.map((document) => {
          const isSelected = selectedDocumentIds.includes(document.id);
          return (
            <label key={document.id} className={`document-card ${isSelected ? 'selected' : ''}`}>
              <input
                type="checkbox"
                checked={isSelected}
                onChange={() => onToggleDocument(document.id)}
              />
              <div>
                <div className="document-card-header">
                  <strong>{document.original_name}</strong>
                  <span className={`status-badge status-${document.status}`}>{formatStatus(document.status)}</span>
                </div>
                <p className="muted-text">{document.file_type.toUpperCase()} • {Math.max(1, Math.round(document.file_size / 1024))} KB</p>
                {document.status !== 'ready' ? (
                  <p className="helper-text document-hint">
                    {document.status === 'processing'
                      ? 'Still processing. It will become queryable once indexing finishes.'
                      : document.status === 'failed'
                        ? 'This document cannot be queried until the ingestion issue is resolved.'
                        : 'Upload completed. Querying will work after processing finishes.'}
                  </p>
                ) : null}
                {document.error_message ? <p className="error-text">{document.error_message}</p> : null}
              </div>
            </label>
          );
        })}
      </div>
    </section>
  );
}
