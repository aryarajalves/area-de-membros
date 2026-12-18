import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import OnlineUsersModal from './OnlineUsersModal';

describe('OnlineUsersModal Component', () => {
  const mockOnlineUsers = [
    { id: 1, name: 'Aryaraj Admin', email: 'aryaraj@test.com', role: 'superadmin' },
    { id: 2, name: 'Carla Aluna', email: 'carla@test.com', role: 'aluno' },
    { id: 3, name: 'Bruno Aluno', email: 'bruno@test.com', role: 'aluno' },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'fake-token');
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockOnlineUsers,
    });
  });

  it('renderiza lista de contatos online, filtra por perfil/busca e permite iniciar DM', async () => {
    const onClose = vi.fn();
    const onStartDm = vi.fn();

    render(
      <OnlineUsersModal
        isOpen={true}
        onClose={onClose}
        onStartDm={onStartDm}
      />
    );

    expect(screen.getByTestId('online-users-modal')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Aryaraj Admin')).toBeInTheDocument();
      expect(screen.getByText('Carla Aluna')).toBeInTheDocument();
      expect(screen.getByText('Bruno Aluno')).toBeInTheDocument();
    });

    // Filtra apenas Alunos
    fireEvent.click(screen.getByTestId('online-role-filter-aluno'));
    expect(screen.queryByText('Aryaraj Admin')).not.toBeInTheDocument();
    expect(screen.getByText('Carla Aluna')).toBeInTheDocument();

    // Busca por nome
    fireEvent.change(screen.getByTestId('search-online-users-input'), {
      target: { value: 'Carla' },
    });
    expect(screen.getByText('Carla Aluna')).toBeInTheDocument();
    expect(screen.queryByText('Bruno Aluno')).not.toBeInTheDocument();

    // Inicia DM direta com Carla
    fireEvent.click(screen.getByTestId('online-user-dm-btn-2'));
    expect(onStartDm).toHaveBeenCalledWith(mockOnlineUsers[1]);

    // Fecha pelo botão Fechar
    fireEvent.click(screen.getByTestId('close-online-users-modal-btn'));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('sincroniza estatísticas ao carregar e pagina a lista com 10 contatos por página', async () => {
    const manyUsers = Array.from({ length: 13 }, (_, idx) => ({
      id: idx + 1,
      name: `Contato Online ${idx + 1}`,
      email: `contato${idx + 1}@test.com`,
      role: idx < 2 ? 'admin' : 'aluno',
    }));

    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => manyUsers,
    });

    const onStatsSynced = vi.fn();
    render(
      <OnlineUsersModal
        isOpen={true}
        onClose={vi.fn()}
        onStartDm={vi.fn()}
        onStatsSynced={onStatsSynced}
      />
    );

    await waitFor(() => {
      expect(screen.getByText('Contato Online 1')).toBeInTheDocument();
    });

    expect(onStatsSynced).toHaveBeenCalledWith({
      total_online: 13,
      superadmins_online: 0,
      admins_online: 2,
      students_online: 11,
    });

    // Página 1 exibe 10 primeiros contatos, não o 11º
    expect(screen.getByText('Contato Online 10')).toBeInTheDocument();
    expect(screen.queryByText('Contato Online 11')).not.toBeInTheDocument();
    expect(screen.getByTestId('online-users-pagination-bar')).toBeInTheDocument();

    // Avança para página 2
    fireEvent.click(screen.getByTestId('online-users-next-page-btn'));
    expect(screen.queryByText('Contato Online 1')).not.toBeInTheDocument();
    expect(screen.getByText('Contato Online 11')).toBeInTheDocument();
    expect(screen.getByText('Contato Online 13')).toBeInTheDocument();

    // Filtrar por Equipe reseta para página 1
    fireEvent.click(screen.getByTestId('online-role-filter-team'));
    expect(screen.getByText('Contato Online 1')).toBeInTheDocument();
    expect(screen.getByText('Contato Online 2')).toBeInTheDocument();
  });

  it('consome resposta paginada real do backend com summary e navega para página 2', async () => {
    global.fetch = vi.fn().mockImplementation((url) => {
      if (String(url).includes('page=2')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            items: [{ id: 11, name: 'Online Pagina 2', email: 'on2@test.com', role: 'aluno' }],
            total: 11,
            page: 2,
            limit: 10,
            total_pages: 2,
            summary: { total_online: 11, superadmins_online: 1, admins_online: 0, students_online: 10 },
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({
          items: [{ id: 1, name: 'Online Pagina 1', email: 'on1@test.com', role: 'superadmin' }],
          total: 11,
          page: 1,
          limit: 10,
          total_pages: 2,
          summary: { total_online: 11, superadmins_online: 1, admins_online: 0, students_online: 10 },
        }),
      });
    });

    const onStatsSynced = vi.fn();
    render(
      <OnlineUsersModal
        isOpen={true}
        onClose={vi.fn()}
        onStartDm={vi.fn()}
        onStatsSynced={onStatsSynced}
      />
    );

    expect(await screen.findByText('Online Pagina 1')).toBeInTheDocument();
    expect(global.fetch).toHaveBeenCalledTimes(1);
    expect(onStatsSynced).toHaveBeenCalledWith({
      total_online: 11,
      superadmins_online: 1,
      admins_online: 0,
      students_online: 10,
    });

    fireEvent.click(screen.getByTestId('online-users-next-page-btn'));
    expect(await screen.findByText('Online Pagina 2')).toBeInTheDocument();
  });
});
