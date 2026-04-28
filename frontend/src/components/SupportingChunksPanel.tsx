import type { SupportingChunk } from '../types/chat';

interface SupportingChunksPanelProps {
  supportingChunks: SupportingChunk[];
}

export function SupportingChunksPanel({ supportingChunks }: SupportingChunksPanelProps) {
  return (
    <section className="supporting-chunks">
      <h4>Supporting Chunks</h4>
      {supportingChunks.length === 0 ? <p className="helper-text">No supporting chunks returned.</p> : null}
      <div className="supporting-chunk-list">
        {supportingChunks.map((chunk) => (
          <article key={chunk.chunk_id} className="supporting-chunk-card">
            <div className="supporting-chunk-header">
              <strong>{chunk.source_label}</strong>
              <span>{chunk.filename}</span>
            </div>
            <p className="muted-text">
              chunk {chunk.chunk_index}
              {chunk.page_number !== null ? ` • page ${chunk.page_number}` : ''}
              {` • score ${chunk.score.toFixed(2)}`}
            </p>
            <p>{chunk.text}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
