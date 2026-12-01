import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import McpConnectionCard from './McpConnectionCard';
import { ToastProvider } from '../../context/ToastContext';

describe('McpConnectionCard Component', () => {
  const defaultProps = {
    cardBg: 'rgba(15, 23, 42, 0.7)',
    cardBorder: '1px solid rgba(255, 255, 255, 0.08)',
    textColor: '#f8fafc',
    subTextColor: '#94a3b8',
    isLightBg: false,
  };

  beforeEach(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: vi.fn().mockResolvedValue(undefined),
      },
      configurable: true,
    });
  });

  it('renderiza a URL do servidor MCP e copia a URL ao clicar', async () => {
    render(
      <ToastProvider>
        <McpConnectionCard {...defaultProps} />
      </ToastProvider>
    );

    expect(screen.getByTestId('mcp-connection-card')).toBeInTheDocument();
    const urlEl = screen.getByTestId('mcp-endpoint-url');
    expect(urlEl.textContent).toContain('/api/v1/mcp');

    fireEvent.click(screen.getByTestId('copy-mcp-url-btn'));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(urlEl.textContent);
    });
  });

  it('expande configuração JSON, lista as 9 ferramentas e copia o JSON', async () => {
    render(
      <ToastProvider>
        <McpConnectionCard {...defaultProps} />
      </ToastProvider>
    );

    expect(screen.queryByTestId('copy-mcp-json-btn')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('toggle-mcp-details-btn'));

    expect(screen.getByTestId('copy-mcp-json-btn')).toBeInTheDocument();
    expect(screen.getByText('create_student')).toBeInTheDocument();
    expect(screen.getByText('set_student_ai_tutor')).toBeInTheDocument();
    expect(screen.getByText('Ferramentas expostas (9):')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('copy-mcp-json-btn'));
    await waitFor(() => {
      expect(navigator.clipboard.writeText).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/mcp')
      );
    });
  });
});
