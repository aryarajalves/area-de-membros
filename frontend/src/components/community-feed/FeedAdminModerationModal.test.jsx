import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import FeedAdminModerationModal from './FeedAdminModerationModal';
import * as feedApi from './communityFeedApi';
import * as strikesApi from './communityStrikesApi';

vi.mock('./communityFeedApi', () => ({
  fetchAdminFeedReports: vi.fn(),
  moderateFeedReport: vi.fn(),
}));

vi.mock('./communityStrikesApi', () => ({
  fetchPendingStrikeAppeals: vi.fn(),
  judgeStrikeAppeal: vi.fn(),
  applyAdminStrike: vi.fn(),
}));

describe('FeedAdminModerationModal Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.alert = vi.fn();
  });

  it('carrega denúncias paginadas e navega para página 2', async () => {
    feedApi.fetchAdminFeedReports
      .mockResolvedValueOnce({
        items: [
          {
            id: 1,
            post_id: 10,
            post_author_id: 2,
            reason: 'spam',
            description: 'Denúncia página 1',
            status: 'pending',
            reporter_name: 'Aluno 1',
            post_content: 'Conteúdo P1',
          },
        ],
        total: 25,
        page: 1,
        limit: 20,
        total_pages: 2,
      })
      .mockResolvedValueOnce({
        items: [
          {
            id: 21,
            post_id: 30,
            post_author_id: 3,
            reason: 'ofensivo',
            description: 'Denúncia página 2',
            status: 'pending',
            reporter_name: 'Aluno 21',
            post_content: 'Conteúdo P2',
          },
        ],
        total: 25,
        page: 2,
        limit: 20,
        total_pages: 2,
      });

    render(<FeedAdminModerationModal isOpen={true} onClose={vi.fn()} onPostDeleted={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText('Denúncias Pendentes (25)')).toBeInTheDocument();
      expect(screen.getByTestId('mod-report-card-1')).toBeInTheDocument();
      expect(screen.getByTestId('mod-reports-pagination')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('mod-next-page-btn'));

    await waitFor(() => {
      expect(feedApi.fetchAdminFeedReports).toHaveBeenCalledWith('pending', 2, 20);
      expect(screen.getByTestId('mod-report-card-21')).toBeInTheDocument();
    });
  });

  it('alterna para aba de recursos de strikes paginada, navega e julga recurso', async () => {
    feedApi.fetchAdminFeedReports.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      limit: 20,
      total_pages: 1,
    });

    strikesApi.fetchPendingStrikeAppeals
      .mockResolvedValueOnce({
        items: [
          {
            id: 50,
            strike_number: 1,
            reason: 'Spam',
            user_name: 'Aluno Recurso 1',
            appeal_reason: 'Foi um engano.',
          },
        ],
        total: 22,
        page: 1,
        limit: 20,
        total_pages: 2,
      })
      .mockResolvedValueOnce({
        items: [
          {
            id: 70,
            strike_number: 2,
            reason: 'Ofensa',
            user_name: 'Aluno Recurso 2',
            appeal_reason: 'Desculpe.',
          },
        ],
        total: 22,
        page: 2,
        limit: 20,
        total_pages: 2,
      })
      .mockResolvedValueOnce({
        items: [],
        total: 21,
        page: 2,
        limit: 20,
        total_pages: 2,
      });

    strikesApi.judgeStrikeAppeal.mockResolvedValueOnce({ id: 70, appeal_status: 'approved' });

    render(<FeedAdminModerationModal isOpen={true} onClose={vi.fn()} onPostDeleted={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByTestId('mod-tab-appeals')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('mod-tab-appeals'));

    await waitFor(() => {
      expect(screen.getByText('Recursos de Strikes (22)')).toBeInTheDocument();
      expect(screen.getByTestId('mod-appeal-card-50')).toBeInTheDocument();
      expect(screen.getByTestId('mod-appeals-pagination')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('mod-next-page-btn'));

    await waitFor(() => {
      expect(strikesApi.fetchPendingStrikeAppeals).toHaveBeenCalledWith('pending', 2, 20);
      expect(screen.getByTestId('mod-appeal-card-70')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('mod-approve-appeal-btn-70'));

    await waitFor(() => {
      expect(strikesApi.judgeStrikeAppeal).toHaveBeenCalledWith(70, 'approve');
    });
  });
});
