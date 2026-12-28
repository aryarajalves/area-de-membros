import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import EditChatMessageModal from './EditChatMessageModal';
import ChatMessageItem from './ChatMessageItem';

const mockAddToast = vi.fn();
vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));

describe('Edição de Mensagem no Chat', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'fake-token');
  });

  it('exibe o botão de editar apenas para o autor da mensagem e exibe badge (editada)', () => {
    const onEditMessage = vi.fn();
    const author = { id: 1, name: 'Aryaraj', role: 'superadmin' };
    const otherUser = { id: 2, name: 'Aluno', role: 'aluno' };
    const msg = {
      id: 101,
      message: 'Olá comunidade!',
      created_at: '2026-12-28T12:00:00Z',
      user: author,
      can_delete: true,
      can_edit: true,
      is_edited: true,
      edited_at: '2026-12-28T12:05:00Z',
      is_deleted: false,
    };

    const { rerender } = render(
      <ChatMessageItem
        message={msg}
        currentUser={author}
        onEditMessage={onEditMessage}
        onDeleteMessage={vi.fn()}
        onToggleLike={vi.fn()}
        onToggleFavorite={vi.fn()}
      />
    );

    expect(screen.getByTestId('edited-badge-101')).toHaveTextContent('(editada)');
    const editBtn = screen.getByTestId('edit-msg-btn-101');
    fireEvent.click(editBtn);
    expect(onEditMessage).toHaveBeenCalledWith(msg);

    // Outro usuário não vê o botão de editar
    rerender(
      <ChatMessageItem
        message={{ ...msg, can_edit: false }}
        currentUser={otherUser}
        onEditMessage={onEditMessage}
        onDeleteMessage={vi.fn()}
        onToggleLike={vi.fn()}
        onToggleFavorite={vi.fn()}
      />
    );
    expect(screen.queryByTestId('edit-msg-btn-101')).not.toBeInTheDocument();
  });

  it('não fecha ao clicar fora, fecha via ESC e envia PATCH ao salvar alteração', async () => {
    const onClose = vi.fn();
    const onMessageEdited = vi.fn();
    const msg = { id: 202, parent_id: null, message: 'Texto antigo' };

    global.fetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        id: 202,
        parent_id: null,
        message: 'Texto atualizado',
        edited_at: '2026-12-28T12:10:00Z',
        is_edited: true,
      }),
    });

    render(
      <EditChatMessageModal
        isOpen={true}
        message={msg}
        onClose={onClose}
        onMessageEdited={onMessageEdited}
      />
    );

    // Clicar no backdrop NÃO fecha o modal
    fireEvent.click(screen.getByTestId('edit-chat-message-modal'));
    expect(onClose).not.toHaveBeenCalled();

    // Altera o texto e salva
    const textarea = screen.getByTestId('edit-chat-message-textarea');
    fireEvent.change(textarea, { target: { value: 'Texto atualizado' } });
    fireEvent.click(screen.getByTestId('save-edit-chat-btn'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/chat/messages/202',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ message: 'Texto atualizado' }),
        })
      );
      expect(onMessageEdited).toHaveBeenCalledWith(
        expect.objectContaining({
          message_id: 202,
          message: 'Texto atualizado',
          is_edited: true,
        })
      );
      expect(mockAddToast).toHaveBeenCalledWith('Mensagem editada com sucesso!', 'success');
      expect(onClose).toHaveBeenCalledTimes(1);
    });
  });

  it('fecha ao pressionar ESC', () => {
    const onClose = vi.fn();
    render(
      <EditChatMessageModal
        isOpen={true}
        message={{ id: 303, message: 'Qualquer texto' }}
        onClose={onClose}
      />
    );
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
