import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import ChatMessageLikesModal from './ChatMessageLikesModal';

const mockAddToast = vi.fn();
vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));

describe('ChatMessageLikesModal Component', () => {
  const mockMessage = {
    id: 42,
    likes_count: 12,
  };

  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'test-token');
  });

  it('não renderiza quando isOpen é falso', () => {
    const { container } = render(
      <ChatMessageLikesModal isOpen={false} message={mockMessage} onClose={vi.fn()} />
    );
    expect(container.firstChild).toBeNull();
  });

  it('carrega até 10 pessoas por página, pagina para a página 2 e só fecha no botão', async () => {
    const page1Users = Array.from({ length: 10 }, (_, idx) => ({
      id: idx + 1,
      name: `Pessoa ${idx + 1}`,
      role: idx === 0 ? 'superadmin' : 'aluno',
      is_online: idx % 2 === 0,
    }));
    const page2Users = [
      { id: 11, name: 'Pessoa 11', role: 'admin', is_online: true },
      { id: 12, name: 'Pessoa 12', role: 'aluno', is_online: false },
    ];

    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url) => {
        if (String(url).includes('page=2')) {
          return Promise.resolve({
            ok: true,
            json: async () => ({
              message_id: 42,
              total_likes: 12,
              page: 2,
              limit: 10,
              total_pages: 2,
              has_next: false,
              has_prev: true,
              users: page2Users,
            }),
          });
        }
        return Promise.resolve({
          ok: true,
          json: async () => ({
            message_id: 42,
            total_likes: 12,
            page: 1,
            limit: 10,
            total_pages: 2,
            has_next: true,
            has_prev: false,
            users: page1Users,
          }),
        });
      })
    );

    const handleClose = vi.fn();
    render(<ChatMessageLikesModal isOpen={true} message={mockMessage} onClose={handleClose} />);

    await waitFor(() => {
      expect(screen.getByText('Pessoa 1')).toBeInTheDocument();
      expect(screen.getByText('Pessoa 10')).toBeInTheDocument();
    });

    expect(screen.getByText('12 pessoas reagiram')).toBeInTheDocument();
    expect(screen.getByText('Página 1 de 2')).toBeInTheDocument();

    // Clicar no backdrop NÃO deve fechar o modal
    fireEvent.click(screen.getByTestId('chat-message-likes-backdrop'));
    expect(handleClose).not.toHaveBeenCalled();

    // Avançar para página 2
    fireEvent.click(screen.getByTestId('likes-pagination-next'));

    await waitFor(() => {
      expect(screen.getByText('Pessoa 11')).toBeInTheDocument();
      expect(screen.getByText('Pessoa 12')).toBeInTheDocument();
      expect(screen.getByText('Página 2 de 2')).toBeInTheDocument();
    });

    // Clicar no botão único de fechar deve chamar onClose
    fireEvent.click(screen.getByTestId('close-likes-modal-btn'));
    expect(handleClose).toHaveBeenCalledTimes(1);
  });
});
