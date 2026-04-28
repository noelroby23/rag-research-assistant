import { useEffect, useMemo, useState } from 'react';

import { sendChatQuery } from './api/chat';
import { ApiError } from './api/client';
import { fetchDocuments, uploadDocument } from './api/documents';
import { createSession, fetchSessionMessages, fetchSessions } from './api/sessions';
import { ChatWindow } from './components/ChatWindow';
import { DocumentList } from './components/DocumentList';
import { SessionSidebar } from './components/SessionSidebar';
import { UploadPanel } from './components/UploadPanel';
import type { UIMessage } from './types/chat';
import type { DocumentItem } from './types/document';
import type { SessionItem } from './types/session';

function mapHistoryMessageToUI(message: { id: string; role: 'user' | 'assistant'; content: string; created_at: string }): UIMessage {
  return {
    id: message.id,
    role: message.role,
    content: message.content,
    createdAt: message.created_at,
    citations: [],
    supportingChunks: [],
  };
}

export default function App() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UIMessage[]>([]);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [isLoadingDocuments, setIsLoadingDocuments] = useState(true);
  const [isLoadingSessions, setIsLoadingSessions] = useState(true);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [appError, setAppError] = useState<string | null>(null);

  const activeSession = useMemo(
    () => sessions.find((session) => session.id === activeSessionId) ?? null,
    [sessions, activeSessionId],
  );

  const selectedDocumentNames = useMemo(
    () => documents.filter((document) => selectedDocumentIds.includes(document.id)).map((document) => document.original_name),
    [documents, selectedDocumentIds],
  );

  const readyDocumentCount = useMemo(
    () => documents.filter((document) => document.status === 'ready').length,
    [documents],
  );

  useEffect(() => {
    void initializeApp();
  }, []);

  async function initializeApp() {
    setAppError(null);
    await Promise.all([loadDocuments(), loadSessions()]);
  }

  async function loadDocuments() {
    setIsLoadingDocuments(true);
    try {
      const data = await fetchDocuments();
      setDocuments(data);
    } catch (error) {
      setAppError(getErrorMessage(error, 'Failed to load documents.'));
    } finally {
      setIsLoadingDocuments(false);
    }
  }

  async function loadSessions(nextActiveSessionId?: string | null) {
    setIsLoadingSessions(true);
    try {
      const data = await fetchSessions();
      setSessions(data);

      const preferredSessionId = nextActiveSessionId ?? activeSessionId;
      const chosenSession = data.find((session) => session.id === preferredSessionId) ?? data[0] ?? null;
      setActiveSessionId(chosenSession?.id ?? null);

      if (chosenSession) {
        await loadSessionHistory(chosenSession.id);
      } else {
        setMessages([]);
      }
    } catch (error) {
      setAppError(getErrorMessage(error, 'Failed to load sessions.'));
    } finally {
      setIsLoadingSessions(false);
    }
  }

  async function loadSessionHistory(sessionId: string) {
    setIsLoadingHistory(true);
    setAppError(null);
    try {
      const response = await fetchSessionMessages(sessionId);
      setMessages(response.messages.map(mapHistoryMessageToUI));
    } catch (error) {
      setAppError(getErrorMessage(error, 'Failed to load session history.'));
      setMessages([]);
    } finally {
      setIsLoadingHistory(false);
    }
  }

  async function handleUpload(file: File) {
    setIsUploading(true);
    setAppError(null);
    try {
      const uploaded = await uploadDocument(file);
      setDocuments((current) => [uploaded, ...current.filter((item) => item.id !== uploaded.id)]);
    } catch (error) {
      throw new Error(getErrorMessage(error, 'Failed to upload document.'));
    } finally {
      setIsUploading(false);
    }
  }

  async function handleCreateSession(title?: string) {
    setIsCreatingSession(true);
    setAppError(null);
    try {
      const session = await createSession(title);
      setSessions((current) => [session, ...current]);
      setActiveSessionId(session.id);
      setMessages([]);
    } catch (error) {
      setAppError(getErrorMessage(error, 'Failed to create session.'));
    } finally {
      setIsCreatingSession(false);
    }
  }

  async function handleSelectSession(sessionId: string) {
    setActiveSessionId(sessionId);
    await loadSessionHistory(sessionId);
  }

  async function handleSendQuestion(question: string) {
    if (!activeSessionId) {
      return;
    }

    setIsSending(true);
    setAppError(null);
    try {
      const response = await sendChatQuery({
        session_id: activeSessionId,
        question,
        document_ids: selectedDocumentIds,
        top_k: 5,
      });

      const nextMessages: UIMessage[] = [
        {
          id: `local-user-${response.message.id}`,
          role: 'user',
          content: question,
        },
        {
          id: response.message.id,
          role: 'assistant',
          content: response.answer,
          createdAt: response.message.created_at,
          citations: response.citations,
          supportingChunks: response.supporting_chunks,
          retrievedCount: response.retrieved_count,
        },
      ];

      setMessages((current) => [...current, ...nextMessages]);
      await refreshSessionsOnly(activeSessionId);
    } catch (error) {
      setAppError(getErrorMessage(error, 'Failed to send question.'));
    } finally {
      setIsSending(false);
    }
  }

  async function refreshSessionsOnly(nextActiveSessionId?: string | null) {
    try {
      const data = await fetchSessions();
      setSessions(data);

      if (!nextActiveSessionId) {
        return;
      }

      const stillExists = data.some((session) => session.id === nextActiveSessionId);
      setActiveSessionId(stillExists ? nextActiveSessionId : data[0]?.id ?? null);
    } catch (error) {
      setAppError(getErrorMessage(error, 'Failed to refresh sessions.'));
    }
  }

  function handleToggleDocument(documentId: string) {
    setSelectedDocumentIds((current) =>
      current.includes(documentId)
        ? current.filter((id) => id !== documentId)
        : [...current, documentId],
    );
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">RAG Research Assistant</p>
          <h1>Grounded document Q&A demo</h1>
          <p className="subtitle">
            Upload source material, pick a chat session, and inspect the evidence behind each answer.
          </p>
        </div>
        <div className="header-note">
          <span>Backend API</span>
          <strong>/api</strong>
        </div>
      </header>

      {appError ? <div className="app-alert error-text">{appError}</div> : null}

      <main className="app-grid">
        <div className="left-column">
          <SessionSidebar
            sessions={sessions}
            activeSessionId={activeSessionId}
            isLoading={isLoadingSessions}
            isCreating={isCreatingSession}
            onCreateSession={handleCreateSession}
            onSelectSession={handleSelectSession}
          />
        </div>

        <div className="center-column">
          <ChatWindow
            activeSession={activeSession}
            messages={messages}
            isLoadingHistory={isLoadingHistory}
            isSending={isSending}
            selectedDocumentNames={selectedDocumentNames}
            readyDocumentCount={readyDocumentCount}
            onSendQuestion={handleSendQuestion}
          />
        </div>

        <div className="right-column">
          <UploadPanel isUploading={isUploading} onUpload={handleUpload} />
          <DocumentList
            documents={documents}
            selectedDocumentIds={selectedDocumentIds}
            isLoading={isLoadingDocuments}
            onToggleDocument={handleToggleDocument}
          />
        </div>
      </main>
    </div>
  );
}

function getErrorMessage(error: unknown, fallback: string) {
  if (error instanceof ApiError || error instanceof Error) {
    return error.message;
  }
  return fallback;
}
