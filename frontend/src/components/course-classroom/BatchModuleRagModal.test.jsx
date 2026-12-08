import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import BatchModuleRagModal from './BatchModuleRagModal';
import ModuleTimelineSidebar from './ModuleTimelineSidebar';

const addToastMock = vi.fn();
vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: addToastMock })
}));

describe('BatchModuleRagModal e botão no ModuleTimelineSidebar', () => {
  const sampleModule = {
    id: 10,
    title: 'Módulo 01 - Astrologia',
    lessons: [
      { id: 101, title: 'Aula 1 - Introdução', duration_seconds: 120 },
      { id: 102, title: 'Aula 2 - Signos', duration_seconds: 240 }
    ]
  };

  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'fake-token');
  });

  it('filtra aulas pendentes (Sem RAG), indexa em lote e dispara lesson-rag-updated', async () => {
    const fetchMock = vi.fn((url) => {
      if (url.includes('/superadmin-audit')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            lessons: {
              '101': { missing_rag: true },
              '102': { missing_rag: false }
            }
          })
        });
      }
      if (url.includes('/tutor-ia/knowledge-base/lessons/101/index')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ chunks_created: 12 })
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
    global.fetch = fetchMock;

    const ragEventSpy = vi.fn();
    window.addEventListener('lesson-rag-updated', ragEventSpy);
    const onClose = vi.fn();

    render(
      <BatchModuleRagModal
        isOpen={true}
        onClose={onClose}
        courseId={5}
        module={sampleModule}
      />
    );

    await waitFor(() => {
      expect(screen.getByText('1 de 2 aula(s) pendente(s) no RAG')).toBeInTheDocument();
    });

    expect(screen.getByTestId('batch-rag-lesson-item-101')).toBeInTheDocument();
    expect(screen.queryByTestId('batch-rag-lesson-item-102')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('btn-start-batch-rag'));

    await waitFor(() => {
      expect(screen.getByText('Indexado (12 chunks)')).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/tutor-ia/knowledge-base/lessons/101/index',
      expect.objectContaining({ method: 'POST' })
    );
    expect(ragEventSpy).toHaveBeenCalledTimes(1);
    expect(addToastMock).toHaveBeenCalledWith(
      expect.stringContaining('1 aula(s) indexada(s)'),
      'success'
    );

    fireEvent.click(screen.getByTestId('checkbox-rag-only-pending'));
    expect(screen.getByTestId('batch-rag-lesson-item-102')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('btn-close-batch-rag-modal'));
    expect(onClose).toHaveBeenCalledTimes(1);

    window.removeEventListener('lesson-rag-updated', ragEventSpy);
  });

  it('aciona onOpenBatchRag ao clicar no ícone de sincronizar RAG no cabeçalho do módulo', () => {
    const onOpenBatchRag = vi.fn();

    render(
      <ModuleTimelineSidebar
        courseId={5}
        modules={[sampleModule]}
        selectedModule={sampleModule}
        activeLesson={sampleModule.lessons[0]}
        totalLessonsCount={2}
        isManager={true}
        onSelectLesson={vi.fn()}
        onOpenBatchRag={onOpenBatchRag}
      />
    );

    const batchRagBtn = screen.getByTestId('timeline-batch-rag-btn-10');
    fireEvent.click(batchRagBtn);

    expect(onOpenBatchRag).toHaveBeenCalledTimes(1);
    expect(onOpenBatchRag).toHaveBeenCalledWith(sampleModule);
  });
});
