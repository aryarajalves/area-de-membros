import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import FeedCommentItem from './FeedCommentItem';

describe('FeedCommentItem (Reações e Threads)', () => {
  const baseComment = {
    id: 10,
    post_id: 1,
    user_id: 2,
    user_name: 'Igor Porssette',
    user_role: 'aluno',
    content: 'Oi, Crassus, tudo bem?',
    media_type: 'text',
    reactions: [{ emoji: '❤️', count: 2, user_reacted: false }],
  };

  it('exibe reações, abre seletor de emojis e aciona onReact e onReply', () => {
    const onReact = vi.fn();
    const onReply = vi.fn();

    render(
      <FeedCommentItem
        comment={baseComment}
        replies={[
          {
            id: 11,
            post_id: 1,
            user_id: 3,
            user_name: 'Crassus Gobbi',
            user_role: 'admin',
            parent_id: 10,
            content: 'Tudo ótimo! Às 20h.',
            media_type: 'text',
            reactions: [],
          },
        ]}
        currentUser={{ id: 3, role: 'admin' }}
        onDelete={vi.fn()}
        onReact={onReact}
        onReply={onReply}
      />
    );

    // Verifica reação existente e thread renderizada
    expect(screen.getByTestId('feed-comment-reaction-badge-10-❤️')).toBeInTheDocument();
    expect(screen.getByTestId('feed-comment-replies-10')).toBeInTheDocument();
    expect(screen.getByText('Tudo ótimo! Às 20h.')).toBeInTheDocument();

    // Clica em Curtir
    fireEvent.click(screen.getByTestId('feed-comment-like-btn-10'));
    expect(onReact).toHaveBeenCalledWith(10, '❤️');

    // Abre seletor de emojis e clica em 🔥
    fireEvent.click(screen.getByTestId('feed-comment-emoji-picker-btn-10'));
    fireEvent.click(screen.getByTestId('feed-comment-emoji-opt-10-🔥'));
    expect(onReact).toHaveBeenCalledWith(10, '🔥');

    // Clica em Responder
    fireEvent.click(screen.getByTestId('feed-comment-reply-btn-10'));
    expect(onReply).toHaveBeenCalledWith(baseComment);
  });
});
