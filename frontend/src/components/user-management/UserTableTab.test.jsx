import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import UserTableTab from './UserTableTab';

describe('UserTableTab Component', () => {
  const mockUsers = [
    {
      id: 1,
      name: 'Super Usuário',
      email: 'super@test.com',
      role: 'superadmin',
      is_active: true,
      phone: null,
      created_at: '2026-09-29T10:00:00Z',
    },
    {
      id: 2,
      name: 'Aluno Com Zap',
      email: 'aluno@zap.com',
      role: 'aluno',
      is_active: true,
      phone: '+55 (11) 98765-4321',
      created_at: '2026-10-01T15:00:00Z',
    },
    {
      id: 3,
      name: 'Admin Sem Zap',
      email: 'admin@semzap.com',
      role: 'admin',
      is_active: true,
      phone: '',
      created_at: '2026-10-01T16:00:00Z',
    },
  ];

  it('renders WhatsApp column header and displays phone link or fallback dash', () => {
    render(
      <UserTableTab
        currentUser={{ id: 1, role: 'superadmin' }}
        filteredUsers={mockUsers}
        paginatedUsers={mockUsers}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[2, 3]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={vi.fn()}
        handleRequestPasswordReset={vi.fn()}
        handleDeleteUser={vi.fn()}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    // Valida o cabeçalho da coluna WhatsApp
    expect(screen.getByText('WhatsApp')).toBeInTheDocument();

    // Valida link de WhatsApp quando coletado
    const zapLink = screen.getByTestId('user-whatsapp-link-2');
    expect(zapLink).toBeInTheDocument();
    expect(zapLink).toHaveTextContent('+55 (11) 98765-4321');
    expect(zapLink).toHaveAttribute('href', 'https://wa.me/5511987654321');
    expect(zapLink).toHaveAttribute('target', '_blank');

    // Valida fallback quando não possui WhatsApp coletado
    const noZap1 = screen.getByTestId('user-no-whatsapp-1');
    expect(noZap1).toHaveTextContent('—');

    const noZap3 = screen.getByTestId('user-no-whatsapp-3');
    expect(noZap3).toHaveTextContent('—');
  });

  it('renders table within users-table-wrapper and contains responsive action classes', () => {
    const { container } = render(
      <UserTableTab
        currentUser={{ id: 1, role: 'superadmin' }}
        filteredUsers={mockUsers}
        paginatedUsers={mockUsers}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[2, 3]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={vi.fn()}
        handleRequestPasswordReset={vi.fn()}
        handleDeleteUser={vi.fn()}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    const wrapper = container.querySelector('.users-table-wrapper');
    expect(wrapper).toBeInTheDocument();
    expect(wrapper.querySelector('.users-table')).toBeInTheDocument();

    const actionsHeader = container.querySelector('.table-actions-header');
    expect(actionsHeader).toBeInTheDocument();
    expect(actionsHeader).toHaveTextContent('Ações');

    const actionCells = container.querySelectorAll('.table-actions-cell');
    expect(actionCells.length).toBeGreaterThan(0);
  });

  it('permite filtrar por data específica e alterar ordenação (mais recente / mais antigo)', () => {
    const handleDateChange = vi.fn();
    const handleSortChange = vi.fn();

    render(
      <UserTableTab
        currentUser={{ id: 1, role: 'superadmin' }}
        filteredUsers={mockUsers}
        paginatedUsers={mockUsers}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        userDateFilter=""
        setUserDateFilter={handleDateChange}
        userSortOrder="newest"
        setUserSortOrder={handleSortChange}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[2, 3]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={vi.fn()}
        handleRequestPasswordReset={vi.fn()}
        handleDeleteUser={vi.fn()}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    const dateInput = screen.getByTestId('filter-user-date-input');
    fireEvent.change(dateInput, { target: { value: '2026-11-16' } });
    expect(handleDateChange).toHaveBeenCalledWith('2026-11-16');

    const sortSelect = screen.getByTestId('sort-user-order-select');
    fireEvent.change(sortSelect, { target: { value: 'oldest' } });
    expect(handleSortChange).toHaveBeenCalledWith('oldest');
  });

  it('exibe badge de bloqueio e botão Desbloquear para usuário com login bloqueado', () => {
    const handleUnlockUser = vi.fn();
    const lockedUsers = [
      {
        ...mockUsers[1],
        is_login_locked: true,
        lockout_remaining_minutes: 6,
      },
      {
        ...mockUsers[2],
        is_login_locked: false,
        lockout_remaining_minutes: 0,
      },
    ];

    render(
      <UserTableTab
        currentUser={{ id: 1, role: 'superadmin' }}
        filteredUsers={lockedUsers}
        paginatedUsers={lockedUsers}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[2, 3]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={vi.fn()}
        handleRequestPasswordReset={vi.fn()}
        handleUnlockUser={handleUnlockUser}
        unlockingUserId={null}
        handleDeleteUser={vi.fn()}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    const badge = screen.getByTestId('locked-status-badge-2');
    expect(badge).toHaveTextContent('Bloqueado (6 min)');
    expect(screen.queryByTestId('locked-status-badge-3')).not.toBeInTheDocument();

    // Desbloquear fica dentro do menu Mais opções
    expect(screen.queryByTestId('unlock-user-btn-2')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('more-actions-btn-2'));

    const unlockBtn = screen.getByTestId('unlock-user-btn-2');
    expect(unlockBtn).toHaveTextContent('Desbloquear acesso');
    expect(screen.queryByTestId('unlock-user-btn-3')).not.toBeInTheDocument();

    fireEvent.click(unlockBtn);
    expect(handleUnlockUser).toHaveBeenCalledWith(lockedUsers[0]);
  });

  it('desabilita o botão Desbloquear enquanto o desbloqueio está em andamento', () => {
    const lockedUser = {
      ...mockUsers[1],
      is_login_locked: true,
      lockout_remaining_minutes: 4,
    };

    render(
      <UserTableTab
        currentUser={{ id: 1, role: 'superadmin' }}
        filteredUsers={[lockedUser]}
        paginatedUsers={[lockedUser]}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[2]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={vi.fn()}
        handleRequestPasswordReset={vi.fn()}
        handleUnlockUser={vi.fn()}
        unlockingUserId={2}
        handleDeleteUser={vi.fn()}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    fireEvent.click(screen.getByTestId('more-actions-btn-2'));
    const unlockBtn = screen.getByTestId('unlock-user-btn-2');
    expect(unlockBtn).toBeDisabled();
    expect(unlockBtn).toHaveTextContent('Desbloqueando...');
  });

  it('exibe apenas Editar e Mais opções na linha, agrupando demais ações no dropdown', () => {
    const handleOpenEdit = vi.fn();
    const handleRequestPasswordReset = vi.fn();
    const handleDeleteUser = vi.fn();

    render(
      <UserTableTab
        currentUser={{ id: 1, role: 'superadmin' }}
        filteredUsers={mockUsers}
        paginatedUsers={mockUsers}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[2, 3]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={handleOpenEdit}
        handleRequestPasswordReset={handleRequestPasswordReset}
        handleDeleteUser={handleDeleteUser}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    // Na linha só aparece Editar e Mais opções
    expect(screen.getByTestId('edit-user-btn-2')).toBeInTheDocument();
    expect(screen.getByTestId('more-actions-btn-2')).toBeInTheDocument();
    expect(screen.queryByTestId('reset-pass-btn-2')).not.toBeInTheDocument();
    expect(screen.queryByTestId('delete-user-btn-2')).not.toBeInTheDocument();

    // Editar funciona diretamente
    fireEvent.click(screen.getByTestId('edit-user-btn-2'));
    expect(handleOpenEdit).toHaveBeenCalledWith(mockUsers[1]);

    // Abre dropdown e aciona Redefinir senha
    fireEvent.click(screen.getByTestId('more-actions-btn-2'));
    expect(screen.getByTestId('more-actions-menu-2')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('reset-pass-btn-2'));
    expect(handleRequestPasswordReset).toHaveBeenCalledWith(mockUsers[1]);
    expect(screen.queryByTestId('more-actions-menu-2')).not.toBeInTheDocument();

    // Abre dropdown novamente e aciona Excluir usuário
    fireEvent.click(screen.getByTestId('more-actions-btn-2'));
    fireEvent.click(screen.getByTestId('delete-user-btn-2'));
    expect(handleDeleteUser).toHaveBeenCalledWith(2, 'Aluno Com Zap');
    expect(screen.queryByTestId('more-actions-menu-2')).not.toBeInTheDocument();

    // Fecha com tecla ESC e ao clicar fora
    fireEvent.click(screen.getByTestId('more-actions-btn-2'));
    expect(screen.getByTestId('more-actions-menu-2')).toBeInTheDocument();
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByTestId('more-actions-menu-2')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('more-actions-btn-2'));
    expect(screen.getByTestId('more-actions-menu-2')).toBeInTheDocument();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByTestId('more-actions-menu-2')).not.toBeInTheDocument();
  });

  it('não exibe opção de excluir no dropdown para o próprio usuário logado', () => {
    render(
      <UserTableTab
        currentUser={{ id: 3, role: 'admin' }}
        filteredUsers={[mockUsers[2]]}
        paginatedUsers={[mockUsers[2]]}
        userRoleFilter="all"
        setUserRoleFilter={vi.fn()}
        selectedUserIds={[]}
        setSelectedUserIds={vi.fn()}
        selectableUserIds={[]}
        isAllUsersSelected={false}
        toggleSelectAllUsers={vi.fn()}
        toggleSelectUser={vi.fn()}
        handleBulkDeleteUsers={vi.fn()}
        handleOpenEdit={vi.fn()}
        handleRequestPasswordReset={vi.fn()}
        handleDeleteUser={vi.fn()}
        usersPage={1}
        setUsersPage={vi.fn()}
        totalUserPages={1}
        pageSize={20}
      />
    );

    fireEvent.click(screen.getByTestId('more-actions-btn-3'));
    expect(screen.getByTestId('reset-pass-btn-3')).toBeInTheDocument();
    expect(screen.queryByTestId('delete-user-btn-3')).not.toBeInTheDocument();
  });
});
