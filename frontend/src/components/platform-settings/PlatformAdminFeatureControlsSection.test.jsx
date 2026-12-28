import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import PlatformAdminFeatureControlsSection from './PlatformAdminFeatureControlsSection';

describe('PlatformAdminFeatureControlsSection (Meu Perfil)', () => {
  const mockAddToast = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('auth_token', 'fake-token');
  });

  it('não renderiza os controles de módulos para alunos', () => {
    const { container } = render(
      <PlatformAdminFeatureControlsSection
        currentUser={{ role: 'aluno' }}
        cardBg="#1e2230"
        cardBorder="1px solid #333"
        textColor="#fff"
        subTextColor="#888"
        addToast={mockAddToast}
      />
    );
    expect(container.firstChild).toBeNull();
  });

  it('renderiza e permite alternar Feed da Comunidade, Vagas & Serviços e Astrologia para Super Admin', async () => {
    global.fetch = vi.fn((url, options = {}) => {
      if (options.method === 'PATCH') {
        const body = JSON.parse(options.body);
        return Promise.resolve({
          ok: true,
          json: async () => body,
        });
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({
          community_feed_students_enabled: false,
          freelance_enabled: true,
          is_astrology_platform: false,
        }),
      });
    });

    render(
      <PlatformAdminFeatureControlsSection
        currentUser={{ role: 'superadmin' }}
        cardBg="#1e2230"
        cardBorder="1px solid #333"
        textColor="#fff"
        subTextColor="#888"
        addToast={mockAddToast}
      />
    );

    const feedSwitch = await screen.findByTestId('switch-community-feed-students');
    const freelanceSwitch = screen.getByTestId('toggle-freelance-enabled-btn');
    expect(screen.getByText('Módulo de Astrologia & Signos Zodiacais')).toBeInTheDocument();

    expect(feedSwitch).toHaveAttribute('aria-checked', 'false');
    fireEvent.click(feedSwitch);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/whitelabel',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ community_feed_students_enabled: true }),
        })
      );
      expect(feedSwitch).toHaveAttribute('aria-checked', 'true');
    });

    expect(freelanceSwitch).toHaveAttribute('aria-checked', 'true');
    fireEvent.click(freelanceSwitch);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/whitelabel',
        expect.objectContaining({
          method: 'PATCH',
          body: JSON.stringify({ freelance_enabled: false }),
        })
      );
      expect(freelanceSwitch).toHaveAttribute('aria-checked', 'false');
    });
  });
});
