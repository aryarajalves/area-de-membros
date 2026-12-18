import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import TutorSuggestionsList from './TutorSuggestionsList';
import { ToastProvider } from '../../context/ToastContext';

describe('TutorSuggestionsList Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renderiza título, filtros e lista de sugestões carregada da API', async () => {
    const mockSuggestions = [
      {
        id: 1,
        user_id: 10,
        student_name: 'Ana Silva',
        student_email: 'ana@example.com',
        course_title: 'Bússola Astrológica',
        lesson_title: 'Sol na Casa 7',
        suggestion_text: 'Poderiam disponibilizar um PDF com resumo dos trânsitos!',
        category: 'platform_improvement',
        status: 'new',
        created_at: '2026-11-06T15:00:00Z'
      }
    ];

    vi.spyOn(global, 'fetch').mockResolvedValueOnce({
      ok: true,
      json: async () => mockSuggestions
    });

    render(
      <ToastProvider>
        <TutorSuggestionsList />
      </ToastProvider>
    );

    expect(screen.getByTestId('tutor-suggestions-list')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Ana Silva')).toBeInTheDocument();
      expect(
        screen.getByText('"Poderiam disponibilizar um PDF com resumo dos trânsitos!"')
      ).toBeInTheDocument();
      expect(screen.getByText('Bússola Astrológica')).toBeInTheDocument();
    });
  });

  it('permite filtrar por status ao clicar nos botões de filtro', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => []
    });

    render(
      <ToastProvider>
        <TutorSuggestionsList />
      </ToastProvider>
    );

    const btnAnalyzing = screen.getByTestId('filter-status-analyzing');
    fireEvent.click(btnAnalyzing);

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('status_filter=analyzing'),
        expect.anything()
      );
    });
  });

  it('exibe alerta e selo quando há demanda de curso sem página de vendas', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValueOnce({
      ok: true,
      json: async () => [
        {
          id: 99,
          user_id: 20,
          student_name: 'Carlos Mendes',
          student_email: 'carlos@example.com',
          course_title: 'Curso Avançado',
          lesson_title: null,
          suggestion_text: 'Aluno demonstrou interesse no curso sem página de vendas.',
          category: 'curso_sem_pagina_vendas',
          status: 'new',
          created_at: '2026-12-18T13:00:00Z'
        }
      ]
    });

    render(
      <ToastProvider>
        <TutorSuggestionsList />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('missing-sales-page-alert')).toBeInTheDocument();
      expect(screen.getByTestId('badge-missing-sales-99')).toBeInTheDocument();
    });
  });
});
