import { describe, it, expect, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import FeedLikesModal from './FeedLikesModal';
import * as communityApi from './communityFeedApi';

vi.mock('./communityFeedApi', () => ({
  fetchFeedPostLikes: vi.fn(),
}));

describe('FeedLikesModal', () => {
  it('renderiza lista de membros que curtiram a postagem', async () => {
    vi.mocked(communityApi.fetchFeedPostLikes).mockResolvedValue([
      { user_id: 1, name: 'Lucas Aluno', avatar_url: null, role: 'student', created_at: '2026-11-10T12:00:00Z' },
      { user_id: 2, name: 'Admin Master', avatar_url: null, role: 'admin', created_at: '2026-11-10T12:05:00Z' },
    ]);

    const onClose = vi.fn();
    render(<FeedLikesModal isOpen={true} postId={100} onClose={onClose} />);

    expect(screen.getByText('Quem Curtiu')).toBeInTheDocument();
    expect(screen.getByText('Carregando membros...')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Lucas Aluno')).toBeInTheDocument();
      expect(screen.getByText('Admin Master')).toBeInTheDocument();
    });

    const closeBtn = screen.getByTestId('feed-likes-modal-close-btn');
    fireEvent.click(closeBtn);
    expect(onClose).toHaveBeenCalled();
  });

  it('exibe mensagem quando ninguém curtiu ainda', async () => {
    vi.mocked(communityApi.fetchFeedPostLikes).mockResolvedValue([]);

    render(<FeedLikesModal isOpen={true} postId={101} onClose={() => {}} />);

    await waitFor(() => {
      expect(screen.getByText('Nenhuma curtida nesta publicação ainda.')).toBeInTheDocument();
    });
  });

  it('consome paginação real do servidor e navega para página 2', async () => {
    vi.mocked(communityApi.fetchFeedPostLikes)
      .mockResolvedValueOnce({
        items: [{ user_id: 1, name: 'Curtiu Pag 1', avatar_url: null, role: 'aluno', created_at: '2026-11-10T12:00:00Z' }],
        total: 25,
        page: 1,
        limit: 20,
        total_pages: 2,
      })
      .mockResolvedValueOnce({
        items: [{ user_id: 21, name: 'Curtiu Pag 2', avatar_url: null, role: 'aluno', created_at: '2026-11-10T11:00:00Z' }],
        total: 25,
        page: 2,
        limit: 20,
        total_pages: 2,
      });

    render(<FeedLikesModal isOpen={true} postId={105} onClose={() => {}} />);

    await waitFor(() => {
      expect(screen.getByText('Curtiu Pag 1')).toBeInTheDocument();
      expect(screen.getByText('25')).toBeInTheDocument();
      expect(screen.getByTestId('feed-likes-pagination')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('feed-likes-next-btn'));

    await waitFor(() => {
      expect(communityApi.fetchFeedPostLikes).toHaveBeenCalledWith(105, 2);
      expect(screen.getByText('Curtiu Pag 2')).toBeInTheDocument();
    });
  });
});
