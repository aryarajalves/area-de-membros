import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LessonRatingsModal from './LessonRatingsModal';
import { ToastProvider } from '../../context/ToastContext';

describe('LessonRatingsModal', () => {
  beforeEach(() => {
    localStorage.setItem('auth_token', 'fake-token');
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        items: [
          {
            id: 1,
            user_id: 99,
            user_name: 'Maria Avaliadora',
            user_email: 'maria@example.com',
            user_avatar: null,
            rating: 5,
            created_at: '2026-12-10T10:00:00Z',
          },
        ],
        total: 1,
        page: 1,
        total_pages: 1,
      }),
    });
  });

  it('fetches and displays users who rated the lesson and closes on button click', async () => {
    const onClose = vi.fn();
    render(
      <ToastProvider>
        <LessonRatingsModal isOpen={true} onClose={onClose} courseId={10} lessonId={20} />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Maria Avaliadora')).toBeInTheDocument();
      expect(screen.getByText('maria@example.com')).toBeInTheDocument();
      expect(screen.getByTestId('rating-user-row-99')).toBeInTheDocument();
      expect(screen.getByTestId('rating-date-99')).toHaveTextContent('10/12/2026');
      expect(screen.getByTestId('rating-date-99')).toHaveTextContent('07:00');
    });

    fireEvent.click(screen.getByTestId('close-lesson-ratings-modal-btn'));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
