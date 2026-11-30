import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ChatSidebar from './ChatSidebar';

const mockAddToast = vi.fn();
vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));

describe('ChatSidebar Marcar Tudo Como Lido / Não Lido', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'test-token');
  });

  it('exibe "Marcar tudo como lido" quando há não lidos, chama mark-all-read e mostra toast de sucesso', async () => {
    const onMarkAllRead = vi.fn();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ total_unread: 0 }),
    });

    render(
      <ChatSidebar
        channels={[
          { id: 'general', name: 'Comunidade Geral', type: 'general', unread_count: 1 },
        ]}
        selectedChannel={{ id: 'general', type: 'general' }}
        onSelectChannel={vi.fn()}
        onMarkAllRead={onMarkAllRead}
      />
    );

    const btn = screen.getByTestId('chat-mark-all-read-btn');
    expect(btn).toHaveTextContent('Marcar tudo como lido');
    fireEvent.click(btn);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/chat/mark-all-read?scope=all',
        expect.objectContaining({ method: 'POST' })
      );
      expect(onMarkAllRead).toHaveBeenCalledTimes(1);
      expect(mockAddToast).toHaveBeenCalledWith(
        'Todas as conversas foram marcadas como lidas!',
        'success'
      );
    });
  });

  it('exibe "Marcar tudo como não lido" quando não há não lidos, chama mark-all-unread e mostra toast', async () => {
    const onMarkAllRead = vi.fn();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ total_unread: 2 }),
    });

    render(
      <ChatSidebar
        channels={[
          { id: 'general', name: 'Comunidade Geral', type: 'general', unread_count: 0 },
        ]}
        selectedChannel={{ id: 'general', type: 'general' }}
        onSelectChannel={vi.fn()}
        onMarkAllRead={onMarkAllRead}
      />
    );

    const btn = screen.getByTestId('chat-mark-all-read-btn');
    expect(btn).toHaveTextContent('Marcar tudo como não lido');
    fireEvent.click(btn);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/chat/mark-all-unread?scope=all',
        expect.objectContaining({ method: 'POST' })
      );
      expect(onMarkAllRead).toHaveBeenCalledTimes(1);
      expect(mockAddToast).toHaveBeenCalledWith(
        'Notificações marcadas como não lidas!',
        'info'
      );
    });
  });
});
