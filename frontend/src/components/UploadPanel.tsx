import { useRef, useState, type ChangeEvent } from 'react';

interface UploadPanelProps {
  isUploading: boolean;
  onUpload: (file: File) => Promise<void>;
}

export function UploadPanel({ isUploading, onUpload }: UploadPanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  async function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    setLocalError(null);
    try {
      await onUpload(file);
      if (inputRef.current) {
        inputRef.current.value = '';
      }
    } catch (error) {
      setLocalError(error instanceof Error ? error.message : 'Upload failed.');
    }
  }

  return (
    <section className="panel upload-panel">
      <div className="panel-header">
        <div>
          <h2>Upload Documents</h2>
          <p>PDF, DOCX, TXT, and Markdown files are supported.</p>
        </div>
      </div>
      <label className="upload-dropzone">
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,.txt,.md"
          onChange={handleFileChange}
          disabled={isUploading}
        />
        <span>{isUploading ? 'Uploading and indexing...' : 'Choose a file to upload'}</span>
      </label>
      {localError ? <p className="error-text">{localError}</p> : null}
    </section>
  );
}
