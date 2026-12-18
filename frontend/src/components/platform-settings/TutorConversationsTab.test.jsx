import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TutorConversationsTab from './TutorConversationsTab';

describe('TutorConversationsTab Component (Fluxo em 3 Etapas)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'test-admin-token');
  });

  it('navega por etapas: alunos -> aulas do aluno -> conversa em ordem cronológica e volta', async () => {
    global.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes('/api/v1/courses')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve([{ id: 1, title: 'Bússola Astrológica' }])
        });
      }
      if (url.includes('/api/v1/tutor-ia/admin/history/students/7/lessons')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            student: { id: 7, name: 'Arya Stark', email: 'arya@exemplo.com' },
            items: [
              {
                course_id: 1,
                course_title: 'Bússola Astrológica',
                module_id: 10,
                module_title: 'Módulo 01',
                lesson_id: 100,
                lesson_title: 'Sol na Casa 7',
                messages_count: 2,
                questions_count: 1,
                total_cost_brl: 0.005,
                last_message_at: '2026-12-03T14:00:00Z'
              }
            ],
            total: 1,
            page: 1,
            limit: 20,
            total_pages: 1
          })
        });
      }
      if (url.includes('/api/v1/tutor-ia/admin/history/students/7/messages')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            student: { id: 7, name: 'Arya Stark', email: 'arya@exemplo.com' },
            context: {
              course_id: 1,
              course_title: 'Bússola Astrológica',
              module_id: 10,
              module_title: 'Módulo 01',
              lesson_id: 100,
              lesson_title: 'Sol na Casa 7'
            },
            items: [
              {
                id: 10,
                role: 'user',
                content: 'Como interpretar o Sol na Casa 7?',
                image_url: '/uploads/tutor_ia/print_teste.png',
                cost_brl: 0,
                created_at: '2026-12-03T13:59:00Z'
              },
              {
                id: 11,
                role: 'assistant',
                content: 'O Sol na Casa 7 ilumina parcerias e relacionamentos.',
                cost_brl: 0.005,
                feedback_rating: 'like',
                created_at: '2026-12-03T14:00:00Z'
              }
            ],
            total: 2,
            page: 1,
            limit: 50,
            total_pages: 1
          })
        });
      }
      if (url.includes('/api/v1/tutor-ia/admin/history/students')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            items: [
              {
                student_id: 7,
                student_name: 'Arya Stark',
                student_email: 'arya@exemplo.com',
                lessons_count: 1,
                messages_count: 2,
                questions_count: 1,
                total_cost_brl: 0.005,
                last_message_at: '2026-12-03T14:00:00Z'
              }
            ],
            total: 1,
            page: 1,
            limit: 15,
            total_pages: 1
          })
        });
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
    });

    render(<TutorConversationsTab />);

    // Etapa 1: Botão do aluno + paginação sempre visível mesmo com 1 página
    expect(await screen.findByText('Histórico de Conversas com Alunos')).toBeInTheDocument();
    expect(screen.getByTestId('tutor-history-pagination')).toHaveTextContent('Página 1 de 1 (1 alunos)');
    expect(screen.getByTestId('btn-prev-page')).toBeDisabled();
    expect(screen.getByTestId('btn-next-page')).toBeDisabled();

    // Alterar itens por página dispara novo fetch com o limit selecionado
    fireEvent.change(screen.getByTestId('select-history-page-size'), { target: { value: '5' } });
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('limit=5'),
        expect.any(Object)
      );
    });

    const studentBtn = await screen.findByTestId('student-history-btn-7');
    expect(studentBtn).toHaveTextContent('Arya Stark');
    expect(studentBtn).toHaveTextContent('1 aula');

    // Clica no aluno -> Etapa 2: Aulas do aluno
    fireEvent.click(studentBtn);
    const lessonBtn = await screen.findByTestId('lesson-history-btn-1-100');
    expect(lessonBtn).toHaveTextContent('Sol na Casa 7');

    // Clica na aula -> Etapa 3: Mensagens em ordem cronológica (pergunta antes da resposta)
    fireEvent.click(lessonBtn);
    expect(await screen.findByText('Como interpretar o Sol na Casa 7?')).toBeInTheDocument();
    expect(screen.getByTestId('admin-history-image-10')).toHaveAttribute('src', '/uploads/tutor_ia/print_teste.png');
    expect(screen.getByText('O Sol na Casa 7 ilumina parcerias e relacionamentos.')).toBeInTheDocument();
    expect(screen.getByText('Útil')).toBeInTheDocument();

    const msgCards = screen.getAllByTestId(/^conversation-item-/);
    expect(msgCards[0]).toHaveAttribute('data-testid', 'conversation-item-10');
    expect(msgCards[1]).toHaveAttribute('data-testid', 'conversation-item-11');

    // Volta para Aulas e depois para Alunos
    fireEvent.click(screen.getByTestId('btn-back-to-lessons'));
    expect(await screen.findByTestId('tutor-history-lessons-step')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('btn-back-to-students'));
    expect(await screen.findByTestId('tutor-history-students-step')).toBeInTheDocument();
  });

  it('permite buscar e filtrar por curso na etapa de alunos', async () => {
    global.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes('/api/v1/courses')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve([{ id: 1, title: 'Bússola Astrológica' }])
        });
      }
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ items: [], total: 0, page: 1, limit: 15, total_pages: 1 })
      });
    });

    render(<TutorConversationsTab />);

    const searchInput = await screen.findByTestId('input-search-conversations');
    fireEvent.change(searchInput, { target: { value: 'Saturno' } });
    fireEvent.change(screen.getByTestId('select-filter-course'), { target: { value: '1' } });
    fireEvent.click(screen.getByTestId('btn-submit-search'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('search=Saturno'),
        expect.any(Object)
      );
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('course_id=1'),
        expect.any(Object)
      );
    });
  });
});
