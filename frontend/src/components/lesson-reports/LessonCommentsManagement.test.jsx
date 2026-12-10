import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LessonCommentsManagement from './LessonCommentsManagement';
import { ToastProvider } from '../../context/ToastContext';

describe('LessonCommentsManagement', () => {
  beforeEach(() => {
    localStorage.setItem('auth_token', 'fake-token');
    global.fetch = vi.fn((url, opts) => {
      if (url === '/api/v1/courses') {
        return Promise.resolve({ ok: true, json: async () => [{ id: 10, title: 'AstroWake', item_type: 'course' }] });
      }
      if (url.startsWith('/api/v1/courses/comments/manage')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            items: [
              {
                id: 50,
                content: 'Amo essas aulas com analogias',
                created_at: '2026-11-15T11:37:00Z',
                course_id: 10,
                course_title: 'AstroWake',
                module_id: 2,
                module_title: 'Os Personagens',
                lesson_id: 3,
                lesson_title: 'Saturno',
                user_id: 7,
                user_name: 'Mireille',
                user_email: 'mireille@example.com',
                likes_count: 1,
                liked_by_me: false,
                replies_count: 0,
                replies: [],
              },
            ],
            total: 1,
            page: 1,
            total_pages: 1,
          }),
        });
      }
      if (url.includes('/api/v1/courses/comments/50/likes')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            items: [{ id: 1, user_id: 7, user_name: 'Mireille', user_email: 'mireille@example.com', rating: 5 }],
            total: 1,
            page: 1,
            total_pages: 1,
          }),
        });
      }
      if (opts?.method === 'POST') {
        return Promise.resolve({ ok: true, json: async () => ({ id: 51, content: 'Obrigado!' }) });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
  });

  it('renders comments, opens likes modal and sends inline reply', async () => {
    render(
      <ToastProvider>
        <LessonCommentsManagement />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('managed-comment-card-50')).toBeInTheDocument();
      expect(screen.getByText('Amo essas aulas com analogias')).toBeInTheDocument();
    });

    // Abre modal de quem curtiu
    fireEvent.click(screen.getByTestId('managed-comment-likes-btn-50'));
    await waitFor(() => {
      expect(screen.getByTestId('comment-likes-modal')).toBeInTheDocument();
      expect(screen.getByTestId('comment-like-user-7')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByTestId('close-comment-likes-modal-btn'));

    // Responde inline
    fireEvent.click(screen.getByTestId('managed-comment-reply-btn-50'));
    fireEvent.change(screen.getByTestId('managed-comment-reply-input-50'), { target: { value: 'Obrigado pelo carinho!' } });
    fireEvent.click(screen.getByTestId('managed-comment-reply-submit-50'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/courses/10/lessons/3/comments',
        expect.objectContaining({ method: 'POST' })
      );
    });
  });
});
