import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ChatMessagesList from './ChatMessagesList';

describe('ChatMessagesList Component', () => {
  beforeEach(() => {
    window.HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it('renders loading state when loading is true', () => {
    render(<ChatMessagesList loading={true} />);

    expect(screen.getByTestId('chat-loading-state')).toBeInTheDocument();
    expect(screen.getByText(/Carregando mensagens da conversa/i)).toBeInTheDocument();
  });

  it('renders empty state when there are no messages', () => {
    render(<ChatMessagesList loading={false} messages={[]} selectedChannel={{ name: 'Geral' }} />);

    expect(screen.getByTestId('chat-empty-state')).toBeInTheDocument();
    expect(screen.getByText(/Nenhuma mensagem ainda/i)).toBeInTheDocument();
  });

  it('renders date separators dividing messages sent on different days', () => {
    const today = new Date();
    const yesterday = new Date();
    yesterday.setDate(yesterday.getDate() - 1);

    const mockMessages = [
      {
        id: 1,
        message: 'Primeira mensagem de ontem',
        created_at: yesterday.toISOString(),
        user: { id: 1, name: 'Aryaraj', role: 'superadmin' },
      },
      {
        id: 2,
        message: 'Segunda mensagem de ontem',
        created_at: yesterday.toISOString(),
        user: { id: 1, name: 'Aryaraj', role: 'superadmin' },
      },
      {
        id: 3,
        message: 'Mensagem de hoje',
        created_at: today.toISOString(),
        user: { id: 2, name: 'Aluno', role: 'aluno' },
      },
      {
        id: 4,
        message: 'Outra mensagem de hoje',
        created_at: today.toISOString(),
        user: { id: 2, name: 'Aluno', role: 'aluno' },
      },
    ];

    render(
      <ChatMessagesList
        loading={false}
        messages={mockMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        onDeleteMessage={vi.fn()}
      />
    );

    // Deve encontrar exatamente 2 separadores de data (Ontem e Hoje)
    const separators = screen.getAllByTestId('chat-date-separator');
    expect(separators).toHaveLength(2);

    expect(screen.getByText('Ontem')).toBeInTheDocument();
    expect(screen.getByText('Hoje')).toBeInTheDocument();

    // Todas as 4 mensagens devem ser renderizadas
    expect(screen.getByText('Primeira mensagem de ontem')).toBeInTheDocument();
    expect(screen.getByText('Segunda mensagem de ontem')).toBeInTheDocument();
    expect(screen.getByText('Mensagem de hoje')).toBeInTheDocument();
    expect(screen.getByText('Outra mensagem de hoje')).toBeInTheDocument();
  });

  it('scrolls into view with auto behavior on initial load and smooth on subsequent new messages', () => {
    const scrollIntoViewMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;

    const initialMessages = [
      {
        id: 1,
        message: 'Mensagem inicial',
        created_at: new Date().toISOString(),
        user: { id: 1, name: 'Aryaraj', role: 'superadmin' },
      },
    ];

    const { rerender } = render(
      <ChatMessagesList
        loading={false}
        messages={initialMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    // Na primeira carga, scroll deve ser instantâneo ('auto') para não pausar animações de GIFs
    expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: 'auto' });

    // Quando chega uma nova mensagem no canal já aberto
    const updatedMessages = [
      ...initialMessages,
      {
        id: 2,
        message: 'Segunda mensagem recebida',
        created_at: new Date().toISOString(),
        user: { id: 2, name: 'Aluno', role: 'aluno' },
      },
    ];

    rerender(
      <ChatMessagesList
        loading={false}
        messages={updatedMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    // Em mensagem subsequente com mesmo canal, deve usar 'smooth'
    expect(scrollIntoViewMock).toHaveBeenLastCalledWith({ behavior: 'smooth' });
  });

  it('does NOT scroll down when an existing message receives a like/reaction update', () => {
    const scrollIntoViewMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;

    const initialMessages = [
      {
        id: 1,
        message: 'Mensagem antiga',
        likes_count: 0,
        liked_by_me: false,
        created_at: new Date().toISOString(),
        user: { id: 2, name: 'Aluno', role: 'aluno' },
      },
      {
        id: 2,
        message: 'Última mensagem',
        likes_count: 0,
        liked_by_me: false,
        created_at: new Date().toISOString(),
        user: { id: 2, name: 'Aluno', role: 'aluno' },
      },
    ];

    const { rerender } = render(
      <ChatMessagesList
        loading={false}
        messages={initialMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    expect(scrollIntoViewMock).toHaveBeenCalledTimes(1);
    scrollIntoViewMock.mockClear();

    // Atualiza curtida na mensagem 1 (sem adicionar nova mensagem)
    const likedMessages = [
      { ...initialMessages[0], likes_count: 1, liked_by_me: true },
      initialMessages[1],
    ];

    rerender(
      <ChatMessagesList
        loading={false}
        messages={likedMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    expect(scrollIntoViewMock).not.toHaveBeenCalled();
  });

  it('does NOT scroll when another user sends a message while user is reading older messages, and shows discrete button', () => {
    const scrollIntoViewMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;

    const initialMessages = [
      {
        id: 1,
        message: 'Mensagem 1',
        created_at: new Date().toISOString(),
        user: { id: 1, name: 'Aryaraj', role: 'superadmin' },
      },
    ];

    const { rerender } = render(
      <ChatMessagesList
        loading={false}
        messages={initialMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    scrollIntoViewMock.mockClear();

    // Simula usuário rolando para cima (longe do fim)
    const container = screen.getByTestId('chat-messages-list');
    Object.defineProperty(container, 'scrollHeight', { value: 1000, configurable: true });
    Object.defineProperty(container, 'clientHeight', { value: 400, configurable: true });
    Object.defineProperty(container, 'scrollTop', { value: 100, configurable: true });
    fireEvent.scroll(container);

    // Outra pessoa envia uma nova mensagem
    const withIncoming = [
      ...initialMessages,
      {
        id: 2,
        message: 'Nova mensagem de outro aluno',
        created_at: new Date().toISOString(),
        user: { id: 99, name: 'Outro Aluno', role: 'aluno' },
      },
    ];

    rerender(
      <ChatMessagesList
        loading={false}
        messages={withIncoming}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    // Não deve puxar o scroll do usuário
    expect(scrollIntoViewMock).not.toHaveBeenCalled();
    const newMsgBtn = screen.getByTestId('chat-new-messages-btn');
    expect(newMsgBtn).toHaveTextContent('Nova mensagem');

    // Ao clicar no botão discreto, rola suavemente e oculta o botão
    fireEvent.click(newMsgBtn);
    expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: 'smooth' });
    expect(screen.queryByTestId('chat-new-messages-btn')).not.toBeInTheDocument();
  });

  it('always scrolls to bottom when the current user sends a new message even if scrolled up', () => {
    const scrollIntoViewMock = vi.fn();
    window.HTMLElement.prototype.scrollIntoView = scrollIntoViewMock;

    const initialMessages = [
      {
        id: 1,
        message: 'Mensagem antiga',
        created_at: new Date().toISOString(),
        user: { id: 2, name: 'Aluno', role: 'aluno' },
      },
    ];

    const { rerender } = render(
      <ChatMessagesList
        loading={false}
        messages={initialMessages}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    scrollIntoViewMock.mockClear();

    const container = screen.getByTestId('chat-messages-list');
    Object.defineProperty(container, 'scrollHeight', { value: 1000, configurable: true });
    Object.defineProperty(container, 'clientHeight', { value: 400, configurable: true });
    Object.defineProperty(container, 'scrollTop', { value: 100, configurable: true });
    fireEvent.scroll(container);

    const withOwnMessage = [
      ...initialMessages,
      {
        id: 2,
        message: 'Minha própria mensagem',
        created_at: new Date().toISOString(),
        user: { id: 1, name: 'Aryaraj', role: 'superadmin' },
      },
    ];

    rerender(
      <ChatMessagesList
        loading={false}
        messages={withOwnMessage}
        currentUser={{ id: 1, role: 'superadmin' }}
        selectedChannel={{ id: 'general', name: 'Geral' }}
      />
    );

    expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: 'smooth' });
  });
});
