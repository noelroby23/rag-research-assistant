import { CitationList } from './CitationList';
import { SupportingChunksPanel } from './SupportingChunksPanel';
import type { UIMessage } from '../types/chat';

interface MessageListProps {
  messages: UIMessage[];
  isLoading: boolean;
  hasActiveSession: boolean;
}

export function MessageList({ messages, isLoading, hasActiveSession }: MessageListProps) {
  if (isLoading) {
    return <div className="empty-state"><strong>Loading chat history...</strong><p>Fetching earlier messages for the selected session.</p></div>;
  }

  if (messages.length === 0) {
    return hasActiveSession ? (
      <div className="empty-state">
        <strong>No messages yet</strong>
        <p>Ask the first question in this session to see an answer, citations, and supporting chunks.</p>
      </div>
    ) : (
      <div className="empty-state">
        <strong>No session selected</strong>
        <p>Create or choose a session from the left sidebar to start a grounded document conversation.</p>
      </div>
    );
  }

  return (
    <div className="message-list">
      {messages.map((message) => (
        <article key={message.id} className={`message-card ${message.role}`}>
          <div className="message-meta">
            <strong>{message.role === 'user' ? 'You' : 'Assistant'}</strong>
            {message.createdAt ? <span>{new Date(message.createdAt).toLocaleString()}</span> : null}
          </div>
          <p className="message-content">{message.content}</p>
          {message.role === 'assistant' ? (
            <div className="assistant-details">
              {typeof message.retrievedCount === 'number' ? (
                <div className="answer-summary">
                  <strong>Retrieved evidence:</strong> {message.retrievedCount} chunk{message.retrievedCount === 1 ? '' : 's'}
                </div>
              ) : null}
              <div>
                <h4>Citations</h4>
                <CitationList citations={message.citations ?? []} />
              </div>
              <SupportingChunksPanel supportingChunks={message.supportingChunks ?? []} />
            </div>
          ) : null}
        </article>
      ))}
    </div>
  );
}
