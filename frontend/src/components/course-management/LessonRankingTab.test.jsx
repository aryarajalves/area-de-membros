import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LessonRankingTab from './LessonRankingTab';

vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: vi.fn() }),
}));

describe('LessonRankingTab', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        items: [
          {
            rank: 1,
            lesson_id: 10,
            lesson_title: 'Aula Campeã',
            module_id: 2,
            module_title: 'Módulo 1',
            course_id: 1,
            course_title: 'Curso Teste',
            average_rating: 4.9,
            total_ratings: 12,
            weighted_score: 4.72,
            completions_count: 35,
            lesson_comments_count: 8,
            tutor_questions_count: 4,
            tutor_likes_count: 3,
            tutor_dislikes_count: 0,
            open_reports_count: 0,
            total_reports_count: 0,
            is_alert: false,
            recent_rating_comments: [
              { id: 1, user_name: 'Ana', rating: 5, comment: 'Didática impecável!' },
            ],
          },
        ],
        total: 1,
        page: 1,
        limit: 15,
        total_pages: 1,
        summary: {
          global_avg_rating: 4.9,
          total_ratings: 12,
          rated_lessons_count: 1,
          alert_lessons_count: 0,
        },
      }),
    });
  });

  it('renderiza KPIs, sinais pedagógicos, comentários e aciona filtros e navegação', async () => {
    const onOpenLesson = vi.fn();
    render(
      <LessonRankingTab
        courses={[{ id: 1, title: 'Curso Teste' }]}
        onOpenLesson={onOpenLesson}
      />
    );

    await waitFor(() => {
      expect(screen.getByTestId('ranking-lesson-card-10')).toBeInTheDocument();
    });

    expect(screen.getByTestId('ranking-global-avg')).toHaveTextContent('4.9');
    expect(screen.getByTestId('ranking-total-ratings')).toHaveTextContent('12');
    expect(screen.getByText(/35 conclusões/)).toBeInTheDocument();
    expect(screen.getByText(/Didática impecável!/)).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('open-ranked-lesson-btn-10'));
    expect(onOpenLesson).toHaveBeenCalledWith({ courseId: 1, moduleId: 2, lessonId: 10 });

    fireEvent.click(screen.getByTestId('ranking-sort-worst'));
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('sort_by=worst'),
        expect.any(Object)
      );
    });

    fireEvent.click(screen.getByTestId('ranking-only-alerts-btn'));
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('only_alerts=true'),
        expect.any(Object)
      );
    });

    fireEvent.click(screen.getByTestId('ranking-only-comments-btn'));
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('only_with_comments=true'),
        expect.any(Object)
      );
    });
  });
});
