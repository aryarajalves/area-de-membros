import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import CreateInviteCollectiveOptions from './CreateInviteCollectiveOptions';
import Login from '../Login';

const mockAddToast = vi.fn();
vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: mockAddToast }),
}));

describe('Convites Coletivos e Rota /cadastro', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    window.history.replaceState({}, '', '/');
  });

  it('permite configurar quantidade de usos e liberação para contas existentes', () => {
    const setMaxUsesMode = vi.fn();
    const setMaxUsesCustom = vi.fn();
    const setAllowExistingUsers = vi.fn();

    const { rerender } = render(
      <CreateInviteCollectiveOptions
        inviteRole="aluno"
        maxUsesMode="single"
        setMaxUsesMode={setMaxUsesMode}
        maxUsesCustom={50}
        setMaxUsesCustom={setMaxUsesCustom}
        allowExistingUsers={false}
        setAllowExistingUsers={setAllowExistingUsers}
      />
    );

    fireEvent.change(screen.getByTestId('invite-max-uses-select'), { target: { value: 'custom' } });
    expect(setMaxUsesMode).toHaveBeenCalledWith('custom');

    fireEvent.click(screen.getByTestId('invite-allow-existing-checkbox'));
    expect(setAllowExistingUsers).toHaveBeenCalledWith(true);

    rerender(
      <CreateInviteCollectiveOptions
        inviteRole="aluno"
        maxUsesMode="custom"
        setMaxUsesMode={setMaxUsesMode}
        maxUsesCustom={50}
        setMaxUsesCustom={setMaxUsesCustom}
        allowExistingUsers={true}
        setAllowExistingUsers={setAllowExistingUsers}
      />
    );

    expect(screen.getByTestId('invite-max-uses-custom-input')).toBeInTheDocument();
  });

  it('abre diretamente o formulário de cadastro público quando acessado em /cadastro', () => {
    global.fetch = vi.fn().mockResolvedValue({ ok: false, json: async () => ({}) });
    window.history.replaceState({}, '', '/cadastro');

    render(<Login onLoginSuccess={vi.fn()} />);

    expect(screen.getByTestId('public-register-container')).toBeInTheDocument();
  });

  it('exibe banner de resgate e chama /api/v1/auth/invites/claim após login com invite_token na URL', async () => {
    window.history.replaceState({}, '', '/login?convite=resgatar&invite_token=tok-coletivo-99&email=lead@test.com');

    global.fetch = vi.fn((url) => {
      if (url === '/api/v1/whitelabel') {
        return Promise.resolve({ ok: true, json: async () => ({ platform_name: 'Área de Membros' }) });
      }
      if (url === '/api/v1/auth/login') {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            access_token: 'jwt-lead',
            user: { id: 7, name: 'Lead Existente', role: 'aluno' },
          }),
        });
      }
      if (url === '/api/v1/auth/invites/claim') {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            claimed: true,
            course_ids: [12],
            message: 'Acesso ao(s) curso(s) liberado com sucesso na sua conta!',
          }),
        });
      }
      return Promise.resolve({ ok: false, json: async () => ({}) });
    });

    const onLoginSuccess = vi.fn();
    render(<Login onLoginSuccess={onLoginSuccess} />);

    expect(screen.getByTestId('login-claim-invite-banner')).toBeInTheDocument();

    const passInput = document.querySelector('input[type="password"]');
    fireEvent.change(passInput, { target: { value: 'SenhaForte123!' } });
    fireEvent.click(screen.getByTestId('login-submit-btn'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/auth/invites/claim',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ token: 'tok-coletivo-99' }),
        })
      );
      expect(mockAddToast).toHaveBeenCalledWith(
        'Acesso ao(s) curso(s) liberado com sucesso na sua conta!',
        'success'
      );
      expect(onLoginSuccess).toHaveBeenCalled();
    });
  });
});
