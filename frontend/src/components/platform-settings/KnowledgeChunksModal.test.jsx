import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import KnowledgeChunksModal from './KnowledgeChunksModal';

describe('KnowledgeChunksModal Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'test-token');
  });

  it('renders modal with list of chunks and handles close button', async () => {
    const handleClose = vi.fn();
    const mockLesson = {
      lesson_id: 12,
      lesson_title: 'Introdução ao RAG',
      course_title: 'Curso de IA',
      module_title: 'Módulo 1'
    };

    global.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes('/api/v1/tutor-ia/knowledge-base/lessons/12/chunks')) {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve([
              {
                id: 1,
                chunk_index: 0,
                start_time_str: '00:00',
                end_time_str: '01:30',
                token_count: 140,
                content: 'Neste primeiro fragmento abordamos a arquitetura do RAG.'
              },
              {
                id: 2,
                chunk_index: 1,
                start_time_str: '01:30',
                end_time_str: '03:00',
                token_count: 160,
                content: 'Agora analisamos as funções de similaridade de cosseno.'
              }
            ])
        });
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
    });

    render(
      <KnowledgeChunksModal
        isOpen={true}
        onClose={handleClose}
        lesson={mockLesson}
        isLightBg={false}
      />
    );

    expect(screen.getByTestId('knowledge-chunks-modal')).toBeInTheDocument();
    expect(await screen.findByText('Chunk #1')).toBeInTheDocument();
    expect(screen.getByText('Neste primeiro fragmento abordamos a arquitetura do RAG.')).toBeInTheDocument();
    expect(screen.getByText('Chunk #2')).toBeInTheDocument();
    expect(screen.getByText('Agora analisamos as funções de similaridade de cosseno.')).toBeInTheDocument();

    const closeBtn = screen.getByTestId('btn-close-chunks-modal');
    fireEvent.click(closeBtn);
    expect(handleClose).toHaveBeenCalledTimes(1);
  });

  it('allows switching between transcript chunks and Q&A pairs', async () => {
    global.fetch = vi.fn().mockImplementation((url) => {
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve([
            {
              id: 1,
              chunk_index: 0,
              chunk_type: 'transcript',
              start_time_str: '00:00',
              end_time_str: '01:00',
              token_count: 50,
              content: 'Texto da transcrição.'
            },
            {
              id: 2,
              chunk_index: 1,
              chunk_type: 'qa_pair',
              question_text: 'O que é RAG?',
              answer_text: 'RAG é Retrieval Augmented Generation.',
              start_time_str: '01:00',
              end_time_str: '02:00',
              token_count: 40,
              content: 'Pergunta: O que é RAG?\nResposta: RAG é Retrieval Augmented Generation.'
            }
          ])
      });
    });

    render(
      <KnowledgeChunksModal
        isOpen={true}
        onClose={vi.fn()}
        lesson={{ lesson_id: 12, lesson_title: 'Aula Teste' }}
      />
    );

    expect(await screen.findByText('Chunk #1')).toBeInTheDocument();
    expect(screen.getByText('Texto da transcrição.')).toBeInTheDocument();

    // Clica na aba Q&A
    const qaTab = screen.getByTestId('tab-chunk-qa');
    fireEvent.click(qaTab);

    expect(await screen.findByText('Q&A #1')).toBeInTheDocument();
    expect(screen.getByText(/O que é RAG\?/i)).toBeInTheDocument();
    expect(screen.getByText(/RAG é Retrieval Augmented Generation/i)).toBeInTheDocument();
  });

  it('renders empty state in Q&A tab and allows clicking button to generate questions and answers', async () => {
    global.fetch = vi.fn().mockImplementation((url, opts) => {
      if (url.includes('/generate-qa') && opts?.method === 'POST') {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({ status: 'success', qa_count: 5 })
        });
      }
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve([
            { id: 1, chunk_index: 0, chunk_type: 'transcript', content: 'Transcrição apenas.' }
          ])
      });
    });

    render(
      <KnowledgeChunksModal
        isOpen={true}
        onClose={vi.fn()}
        lesson={{ lesson_id: 15, lesson_title: 'Aula Sem Q&A' }}
      />
    );

    // Clica na aba Q&A
    const qaTab = screen.getByTestId('tab-chunk-qa');
    fireEvent.click(qaTab);

    // Empty state visível com botão de gerar
    expect(await screen.findByTestId('qa-empty-state')).toBeInTheDocument();
    const genBtn = screen.getByTestId('btn-generate-qa-modal-empty');
    expect(genBtn).toBeInTheDocument();

    fireEvent.click(genBtn);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/tutor-ia/knowledge-base/lessons/15/generate-qa',
        expect.objectContaining({ method: 'POST' })
      );
    });
  });

  it('returns null when isOpen is false', () => {
    const { container } = render(
      <KnowledgeChunksModal isOpen={false} onClose={vi.fn()} lesson={{ lesson_id: 1 }} />
    );
    expect(container.firstChild).toBeNull();
  });

  it('permite editar uma pergunta e resposta (Q&A) e enviar novamente para o banco vetorial', async () => {
    const fetchMock = vi.fn().mockImplementation((url, opts) => {
      if (url.includes('/api/v1/tutor-ia/knowledge-base/chunks/2/qa') && opts?.method === 'PUT') {
        return Promise.resolve({
          ok: true,
          json: () =>
            Promise.resolve({
              status: 'success',
              message: 'Pergunta e resposta atualizadas e re-indexadas no banco vetorial com sucesso!',
              chunk: {
                id: 2,
                chunk_index: 1,
                chunk_type: 'qa_pair',
                question_text: 'Qual a verdadeira origem de Kiron?',
                answer_text: 'Kiron é filho de Cronos e da ninfa Filira.',
                start_time_str: '01:00',
                end_time_str: '02:00',
                token_count: 18,
                content: 'Pergunta: Qual a verdadeira origem de Kiron?\nResposta: Kiron é filho de Cronos e da ninfa Filira.'
              }
            })
        });
      }
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve([
            {
              id: 2,
              chunk_index: 1,
              chunk_type: 'qa_pair',
              question_text: 'Qual é a origem do mito de Kiron?',
              answer_text: 'Texto antigo incorreto.',
              start_time_str: '01:00',
              end_time_str: '02:00',
              token_count: 10,
              content: 'Pergunta: Qual é a origem do mito de Kiron?\nResposta: Texto antigo incorreto.'
            }
          ])
      });
    });
    global.fetch = fetchMock;

    render(
      <KnowledgeChunksModal
        isOpen={true}
        onClose={vi.fn()}
        lesson={{ lesson_id: 12, lesson_title: 'Kiron' }}
      />
    );

    fireEvent.click(screen.getByTestId('tab-chunk-qa'));

    const editBtn = await screen.findByTestId('btn-edit-qa-2');
    fireEvent.click(editBtn);

    const questionInput = screen.getByTestId('input-edit-qa-question-2');
    const answerInput = screen.getByTestId('input-edit-qa-answer-2');

    fireEvent.change(questionInput, { target: { value: 'Qual a verdadeira origem de Kiron?' } });
    fireEvent.change(answerInput, { target: { value: 'Kiron é filho de Cronos e da ninfa Filira.' } });

    fireEvent.click(screen.getByTestId('btn-save-edit-qa-2'));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        '/api/v1/tutor-ia/knowledge-base/chunks/2/qa',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({
            question_text: 'Qual a verdadeira origem de Kiron?',
            answer_text: 'Kiron é filho de Cronos e da ninfa Filira.'
          })
        })
      );
    });

    expect(await screen.findByText(/Qual a verdadeira origem de Kiron\?/i)).toBeInTheDocument();
    expect(screen.getByText(/Kiron é filho de Cronos e da ninfa Filira\./i)).toBeInTheDocument();
    expect(screen.getByText('~18 palavras/tokens')).toBeInTheDocument();
  });
});
