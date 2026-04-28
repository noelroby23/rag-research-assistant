import { useState, type FormEvent } from 'react';

import type { SessionItem } from '../types/session';

interface SessionSidebarProps {
  sessions: SessionItem[];
  activeSessionId: string | null;
  isLoading: boolean;
  isCreating: boolean;
  onCreateSession: (title?: string) => Promise<void>;
  onSelectSession: (sessionId: string) => void;
}

export function SessionSidebar({
  sessions,
  activeSessionId,
  isLoading,
  isCreating,
  onCreateSession,
  onSelectSession,
}: SessionSidebarProps) {
  const [draftTitle, setDraftTitle] = useState('');

  async function handleCreateSession(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await onCreateSession(draftTitle);
    setDraftTitle('');
  }

  return (
    <aside className="panel session-sidebar">
      <div className="panel-header">
        <div>
          <h2>Chat Sessions</h2>
          <p>Create a session, then ask questions against your uploaded documents.</p>
        </div>
      </div>

      <div className="selection-summary">
        {activeSessionId ? <><strong>Selected session:</strong> ready for questions.</> : <><strong>No session selected.</strong> Create one to start a chat.</>}
      </div>

      <form className="session-form" onSubmit={handleCreateSession}>
        <input
          type="text"
          placeholder="Optional session title"
          value={draftTitle}
          onChange={(event) => setDraftTitle(event.target.value)}
          disabled={isCreating}
        />
        <button type="submit" disabled={isCreating}>
          {isCreating ? 'Creating...' : 'New Session'}
        </button>
      </form>

      {isLoading ? <p className="helper-text">Loading sessions...</p> : null}
      {!isLoading && sessions.length === 0 ? (
        <div className="empty-state compact-empty-state">
          <strong>No sessions yet</strong>
          <p>Create a session to keep a chat history for your questions and answers.</p>
        </div>
      ) : null}

      <div className="session-list">
        {sessions.map((session) => (
          <button
            key={session.id}
            type="button"
            className={`session-item ${activeSessionId === session.id ? 'active' : ''}`}
            onClick={() => onSelectSession(session.id)}
          >
            <strong>{session.title}</strong>
            {activeSessionId === session.id ? <small className="active-session-label">Current session</small> : null}
            <span>{new Date(session.updated_at ?? session.created_at).toLocaleString()}</span>
          </button>
        ))}
      </div>
    </aside>
  );
}
