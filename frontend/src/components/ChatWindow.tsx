import { useState, type FormEvent } from 'react';

import { MessageList } from './MessageList';
import type { UIMessage } from '../types/chat';
import type { SessionItem } from '../types/session';

interface ChatWindowProps {
  activeSession: SessionItem | null;
  messages: UIMessage[];
  isLoadingHistory: boolean;
  isSending: boolean;
  selectedDocumentNames: string[];
  readyDocumentCount: number;
  onSendQuestion: (question: string) => Promise<void>;
}

export function ChatWindow({
  activeSession,
  messages,
  isLoadingHistory,
  isSending,
  selectedDocumentNames,
  readyDocumentCount,
  onSendQuestion,
}: ChatWindowProps) {
  const [question, setQuestion] = useState('');

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion) {
      return;
    }

    await onSendQuestion(trimmedQuestion);
    setQuestion('');
  }

  return (
    <section className="panel chat-window">
      <div className="panel-header">
        <div>
          <h2>{activeSession ? activeSession.title : 'Select a Session'}</h2>
          <p>
            {activeSession
              ? 'Ask grounded questions and review the retrieved evidence.'
              : 'Create or choose a session from the sidebar to begin.'}
          </p>
        </div>
      </div>

      <div className="chat-context-bar">
        <div className="context-pill">
          <strong>Session</strong>
          <span>{activeSession ? activeSession.title : 'No session selected'}</span>
        </div>
        <div className="context-pill">
          <strong>Querying</strong>
          <span>
            {selectedDocumentNames.length > 0
              ? `${selectedDocumentNames.length} selected document${selectedDocumentNames.length === 1 ? '' : 's'}`
              : readyDocumentCount > 0
                ? `All ${readyDocumentCount} ready document${readyDocumentCount === 1 ? '' : 's'}`
                : 'No ready documents yet'}
          </span>
        </div>
      </div>

      {selectedDocumentNames.length > 0 ? (
        <div className="selected-documents-preview">
          {selectedDocumentNames.map((name) => (
            <span key={name} className="selected-doc-chip">{name}</span>
          ))}
        </div>
      ) : null}

      {isSending ? (
        <div className="loading-banner">Sending question and waiting for grounded answer...</div>
      ) : null}

      <div className="chat-history">
        <MessageList messages={messages} isLoading={isLoadingHistory} hasActiveSession={Boolean(activeSession)} />
      </div>

      <form className="chat-form" onSubmit={handleSubmit}>
        <textarea
          placeholder={activeSession ? 'Ask a question about your uploaded documents...' : 'Create a session first'}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          disabled={!activeSession || isSending}
          rows={4}
        />
        <button type="submit" disabled={!activeSession || isSending || question.trim().length === 0}>
          {isSending ? 'Sending...' : 'Ask Question'}
        </button>
      </form>
    </section>
  );
}
