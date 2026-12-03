import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import TutorChatHeader from './TutorChatHeader';

describe('TutorChatHeader Component', () => {
  it('renders tutor name and triggers actions correctly', () => {
    const handleClear = vi.fn();
    const handleRefresh = vi.fn();
    const handleIndex = vi.fn();
    const handleExport = vi.fn();

    render(
      <TutorChatHeader
        tutorName="Sofia - Tutora IA"
        hasMessages={true}
        onClearHistory={handleClear}
        onRefresh={handleRefresh}
        onExportChat={handleExport}
        isManager={true}
        onIndexRagLesson={handleIndex}
      />
    );

    expect(screen.getByText('Sofia - Tutora IA da Aula')).toBeInTheDocument();

    const exportBtn = screen.getByTestId('btn-export-tutor-chat');
    fireEvent.click(exportBtn);
    expect(handleExport).toHaveBeenCalled();

    const clearBtn = screen.getByTestId('btn-clear-tutor-history');
    fireEvent.click(clearBtn);
    expect(handleClear).toHaveBeenCalled();

    const refreshBtn = screen.getByTestId('btn-refresh-tutor');
    fireEvent.click(refreshBtn);
    expect(handleRefresh).toHaveBeenCalled();

    const indexBtn = screen.getByTestId('btn-index-lesson-rag');
    fireEvent.click(indexBtn);
    expect(handleIndex).toHaveBeenCalled();

    expect(screen.getByTestId('lesson-rag-status-badge')).toHaveTextContent('RAG Não Indexado');
  });

  it('shows RAG Indexado badge with count when ragIndexed is true and hides for students', () => {
    const { rerender } = render(
      <TutorChatHeader
        isManager={true}
        ragIndexed={true}
        ragChunksCount={12}
        onIndexRagLesson={vi.fn()}
      />
    );
    expect(screen.getByTestId('lesson-rag-status-badge')).toHaveTextContent('RAG Indexado (12)');

    rerender(
      <TutorChatHeader
        isManager={false}
        ragIndexed={true}
        ragChunksCount={12}
      />
    );
    expect(screen.queryByTestId('lesson-rag-status-badge')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-index-lesson-rag')).not.toBeInTheDocument();
  });

  it('shows RAG Parcial badge when ragStatus is partial for multipart lessons', () => {
    render(
      <TutorChatHeader
        isManager={true}
        ragStatus="partial"
        partsCount={3}
        indexedPartsCount={1}
        onIndexRagLesson={vi.fn()}
      />
    );
    expect(screen.getByTestId('lesson-rag-status-badge')).toHaveTextContent('RAG Parcial (1/3 partes)');
  });
});
