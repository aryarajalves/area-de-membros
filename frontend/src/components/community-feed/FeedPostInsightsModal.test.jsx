import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import FeedPostInsightsModal from './FeedPostInsightsModal';
import * as feedApi from './communityFeedApi';

vi.mock('./communityFeedApi', () => ({
  fetchFeedPostInsights: vi.fn(),
}));

describe('FeedPostInsightsModal Component', () => {
  const mockInsights = {
    post_id: 42,
    views_count: 120,
    likes_count: 24,
    comments_count: 6,
    bookmarks_count: 5,
    total_interactions: 35,
    engagement_rate: 29.17,
    recent_viewers: [
      {
        user_id: 1,
        name: 'Carlos Aluno',
        role: 'aluno',
        avatar_url: null,
        viewed_at: new Date().toISOString(),
      },
      {
        user_id: 2,
        name: 'Ana Professora',
        role: 'admin',
        avatar_url: null,
        viewed_at: new Date().toISOString(),
      },
    ],
    created_at: new Date().toISOString(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('does not render when isOpen is false', () => {
    render(<FeedPostInsightsModal isOpen={false} postId={42} onClose={() => {}} />);
    expect(screen.queryByTestId('feed-post-insights-modal')).not.toBeInTheDocument();
  });

  it('loads and displays KPIs, interaction stats and recent viewers when open', async () => {
    feedApi.fetchFeedPostInsights.mockResolvedValueOnce(mockInsights);

    render(<FeedPostInsightsModal isOpen={true} postId={42} onClose={() => {}} />);

    expect(screen.getByText(/Calculando métricas e alcance/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByTestId('kpi-views')).toHaveTextContent('120');
      expect(screen.getByTestId('kpi-interactions')).toHaveTextContent('35');
      expect(screen.getByTestId('kpi-rate')).toHaveTextContent('29.17%');
      expect(screen.getByTestId('stat-likes')).toHaveTextContent('24');
      expect(screen.getByTestId('stat-comments')).toHaveTextContent('6');
      expect(screen.getByTestId('stat-bookmarks')).toHaveTextContent('5');
      expect(screen.getByText('Carlos Aluno')).toBeInTheDocument();
      expect(screen.getByText('Ana Professora')).toBeInTheDocument();
    });
  });

  it('displays error message when API call fails', async () => {
    feedApi.fetchFeedPostInsights.mockRejectedValueOnce(
      new Error('Apenas o autor da publicação pode ver os insights.')
    );

    render(<FeedPostInsightsModal isOpen={true} postId={42} onClose={() => {}} />);

    await waitFor(() => {
      expect(screen.getByTestId('feed-insights-error')).toHaveTextContent(
        'Apenas o autor da publicação pode ver os insights.'
      );
    });
  });

  it('calls onClose when close button is clicked', async () => {
    feedApi.fetchFeedPostInsights.mockResolvedValueOnce(mockInsights);
    const onClose = vi.fn();

    render(<FeedPostInsightsModal isOpen={true} postId={42} onClose={onClose} />);

    await waitFor(() => {
      expect(screen.getByTestId('feed-insights-close-btn')).toBeInTheDocument();
    });

    const closeBtn = screen.getByTestId('feed-insights-close-btn');
    fireEvent.click(closeBtn);
    expect(onClose).toHaveBeenCalled();
  });

  it('exibe data e horário oficial de Brasília e pagina em 15 pessoas por página', async () => {
    const page1Viewers = Array.from({ length: 15 }, (_, idx) => ({
      user_id: idx + 1,
      name: `Aluno Página 1 - ${idx + 1}`,
      role: 'aluno',
      avatar_url: null,
      viewed_at: '2026-11-30T18:03:00Z', // 15:03 em Brasília (UTC-3)
    }));

    const page2Viewers = [
      {
        user_id: 16,
        name: 'Aluno Página 2 - 16',
        role: 'aluno',
        avatar_url: null,
        viewed_at: '2026-11-30T19:45:00Z', // 16:45 em Brasília (UTC-3)
      },
    ];

    feedApi.fetchFeedPostInsights
      .mockResolvedValueOnce({
        post_id: 42,
        views_count: 16,
        likes_count: 2,
        comments_count: 1,
        bookmarks_count: 0,
        total_interactions: 3,
        engagement_rate: 18.75,
        viewers_total: 16,
        viewers_page: 1,
        viewers_limit: 15,
        viewers_total_pages: 2,
        viewers_has_next: true,
        viewers_has_prev: false,
        recent_viewers: page1Viewers,
        created_at: '2026-11-30T12:00:00Z',
      })
      .mockResolvedValueOnce({
        post_id: 42,
        views_count: 16,
        likes_count: 2,
        comments_count: 1,
        bookmarks_count: 0,
        total_interactions: 3,
        engagement_rate: 18.75,
        viewers_total: 16,
        viewers_page: 2,
        viewers_limit: 15,
        viewers_total_pages: 2,
        viewers_has_next: false,
        viewers_has_prev: true,
        recent_viewers: page2Viewers,
        created_at: '2026-11-30T12:00:00Z',
      });

    render(<FeedPostInsightsModal isOpen={true} postId={42} onClose={() => {}} />);

    await waitFor(() => {
      expect(screen.getByText('Aluno Página 1 - 1')).toBeInTheDocument();
      expect(screen.getByTestId('feed-insights-viewer-time-1')).toHaveTextContent('30/11/2026 às 15:03');
      expect(screen.getByTestId('insights-pagination-info')).toHaveTextContent('Página 1 de 2');
    });

    expect(feedApi.fetchFeedPostInsights).toHaveBeenCalledWith(42, 1, 15);

    fireEvent.click(screen.getByTestId('insights-pagination-next'));

    await waitFor(() => {
      expect(screen.getByText('Aluno Página 2 - 16')).toBeInTheDocument();
      expect(screen.getByTestId('feed-insights-viewer-time-16')).toHaveTextContent('30/11/2026 às 16:45');
      expect(screen.getByTestId('insights-pagination-info')).toHaveTextContent('Página 2 de 2');
    });

    expect(feedApi.fetchFeedPostInsights).toHaveBeenCalledWith(42, 2, 15);
  });
});
