import type { Citation } from '../types/chat';

interface CitationListProps {
  citations: Citation[];
}

export function CitationList({ citations }: CitationListProps) {
  if (citations.length === 0) {
    return <p className="helper-text">No citations referenced in the answer.</p>;
  }

  return (
    <div className="citation-list">
      {citations.map((citation) => (
        <div key={citation.chunk_id} className="citation-chip">
          <strong>{citation.filename}</strong>
          <span>
            chunk {citation.chunk_index}
            {citation.page_number !== null ? ` • page ${citation.page_number}` : ''}
          </span>
        </div>
      ))}
    </div>
  );
}
