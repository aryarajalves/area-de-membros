import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Login from './Login';

const addToastMock = vi.fn();
vi.mock('../context/ToastContext', () => ({
  useToast: () => ({ addToast: addToastMock })
}));

describe('Fluxo de Redefinir Senha no Login', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('exibe link Redefinir senha abaixo de Criar conta, abre modal e envia solicitação por e-mail', async () => {
    global.fetch = vi.fn().mockImplementation((url, opts) => {
      if (url.includes('/api/v1/auth/forgot-password') && opts?.method === 'POST') {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            message: 'Se o e-mail estiver cadastrado, enviaremos um link para redefinir sua senha.'
          })
        });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });

    render(<Login onLoginSuccess={vi.fn()} />);

    const forgotBtn = screen.getByTestId('go-to-forgot-password-btn');
    expect(forgotBtn).toBeInTheDocument();
    fireEvent.click(forgotBtn);

    expect(screen.getByTestId('forgot-password-modal')).toBeInTheDocument();

    const emailInput = screen.getByTestId('forgot-password-email-input');
    fireEvent.change(emailInput, { target: { value: 'aluno@teste.com' } });
    fireEvent.click(screen.getByTestId('forgot-password-submit-btn'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/auth/forgot-password',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ email: 'aluno@teste.com' })
        })
      );
    });

    expect(await screen.findByTestId('forgot-password-success')).toBeInTheDocument();
    expect(addToastMock).toHaveBeenCalledWith(
      expect.stringContaining('Se o e-mail estiver cadastrado'),
      'success'
    );

    fireEvent.click(screen.getByTestId('btn-close-forgot-password-modal'));
    expect(screen.queryByTestId('forgot-password-modal')).not.toBeInTheDocument();
  });
});
