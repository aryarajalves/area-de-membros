import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import LockedUsersAlertBanner from './LockedUsersAlertBanner';

describe('LockedUsersAlertBanner', () => {
  it('não renderiza quando não há usuários bloqueados e filtro está inativo', () => {
    render(
      <LockedUsersAlertBanner
        lockedUsersCount={0}
        userLockedOnly={false}
        onToggleLockedFilter={vi.fn()}
      />
    );
    expect(screen.queryByTestId('locked-users-alert-banner')).not.toBeInTheDocument();
  });

  it('exibe alerta com contagem singular e aciona filtro ao clicar em Ver bloqueados', () => {
    const onToggle = vi.fn();
    render(
      <LockedUsersAlertBanner
        lockedUsersCount={1}
        userLockedOnly={false}
        onToggleLockedFilter={onToggle}
      />
    );
    expect(screen.getByTestId('locked-users-alert-banner')).toBeInTheDocument();
    expect(screen.getByText(/1 usuário está com a conta temporariamente bloqueada/i)).toBeInTheDocument();

    const btn = screen.getByTestId('toggle-locked-users-filter-btn');
    expect(btn).toHaveTextContent('Ver bloqueados');
    fireEvent.click(btn);
    expect(onToggle).toHaveBeenCalledTimes(1);
  });

  it('exibe texto para desfazer filtro quando userLockedOnly está ativo', () => {
    render(
      <LockedUsersAlertBanner
        lockedUsersCount={2}
        userLockedOnly={true}
        onToggleLockedFilter={vi.fn()}
      />
    );
    expect(screen.getByText(/2 usuários estão com a conta temporariamente bloqueada/i)).toBeInTheDocument();
    expect(screen.getByTestId('toggle-locked-users-filter-btn')).toHaveTextContent('Mostrar todos os usuários');
  });
});
