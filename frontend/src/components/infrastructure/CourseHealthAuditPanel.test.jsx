import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import CourseHealthAuditPanel from './CourseHealthAuditPanel';
import { ToastProvider } from '../../context/ToastContext';

const mockAuditResult = {
  id: 42,
  trigger_type: 'manual',
  scope: 'all',
  target_course_id: null,
  target_course_title: null,
  status: 'warning',
  total_courses: 1,
  total_lessons: 5,
  healthy_lessons: 4,
  warning_count: 1,
  error_count: 0,
  duration_ms: 120.5,
  avg_db_query_ms: 18.4,
  max_db_query_ms: 25.2,
  total_sql_queries: 9,
  issues: [
    {
      course_id: 1,
      course_title: 'AstroWake',
      module_title: 'Módulo 1',
      lesson_id: 10,
      lesson_title: 'Touro',
      severity: 'warning',
      category: 'quiz',
      message: 'Pergunta de quiz sem alternativa marcada como correta.',
      recommendation: 'Edite as perguntas do Quiz e marque pelo menos 1 alternativa como correta.',
    },
  ],
  perf_metrics: {
    vitrine_ms: 4.2,
    media_avg_ttfb_ms: 32.0,
    completion_simulation: { tested: true, ok: true, duration_ms: 6.1 },
    courses_detail: [
      { course_id: 1, title: 'AstroWake', modules_count: 1, lessons_count: 5, load_ms: 18.4, sql_queries: 7, perf_status: 'fast' },
    ],
    platform_checks: {
      tutorials_checked: 2,
      webhooks: { active: 1, recent_failures: 0 },
      integrations: {
        redis: { status: 'ok', detail: 'Conectado (1.2 ms)' },
        storage_b2: { status: 'ok', detail: 'Credenciais B2 configuradas' },
        email: { status: 'ok', detail: 'Resend configurado' },
        tutor_ia: { status: 'ok', detail: 'Ativo (12 chunks)' },
      },
      checklist: [
        { id: 'lessons_media', label: 'Vídeos, Textos, Quizzes e Anexos', status: 'warning', detail: '4/5 aulas saudáveis' },
        { id: 'bundles', label: 'Combos (CourseBundle)', status: 'ok', detail: '2 vínculo(s) verificado(s)' },
      ],
    },
  },
  created_at: '2026-12-10T15:00:00Z',
};

describe('CourseHealthAuditPanel', () => {
  beforeEach(() => {
    localStorage.setItem('auth_token', 'fake-token');
    global.fetch = vi.fn((url, opts) => {
      if (url.includes('/api/v1/course-audit/courses')) {
        return Promise.resolve({ ok: true, json: async () => [{ id: 1, title: 'AstroWake' }] });
      }
      if (url.includes('/api/v1/course-audit/history/') && opts?.method === 'PATCH') {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            ...mockAuditResult,
            perf_metrics: {
              ...mockAuditResult.perf_metrics,
              ui_audit: JSON.parse(opts.body),
            },
          }),
        });
      }
      if (url.includes('/api/v1/course-audit/history') && (!opts || opts.method !== 'DELETE')) {
        return Promise.resolve({ ok: true, json: async () => ({ items: [mockAuditResult], total: 1, page: 1, total_pages: 1 }) });
      }
      if (url.includes('/api/v1/course-audit/run')) {
        return Promise.resolve({ ok: true, json: async () => mockAuditResult });
      }
      if (opts?.method === 'DELETE') {
        return Promise.resolve({ ok: true, json: async () => ({ message: 'ok' }) });
      }
      return Promise.resolve({ ok: true, json: async () => ({}) });
    });
  });

  it('renders audit summary, performance metrics and issues from history', async () => {
    render(
      <ToastProvider>
        <CourseHealthAuditPanel />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getAllByText('18.4 ms').length).toBeGreaterThan(0);
      expect(screen.getByText('OK (6.1 ms)')).toBeInTheDocument();
      expect(screen.getByText(/Pergunta de quiz sem alternativa/)).toBeInTheDocument();
      expect(screen.getByTestId('platform-integrations-health')).toBeInTheDocument();
      expect(screen.getByText('Conectado (1.2 ms)')).toBeInTheDocument();
      expect(screen.getByTestId('audit-issue-recommendation')).toHaveTextContent('Como resolver:');
      expect(screen.getByTestId('audit-history-pagination')).toBeInTheDocument();
      expect(screen.getByTestId('audit-checklist-section')).toBeInTheDocument();
      expect(screen.getByTestId('audit-checklist-item-bundles')).toBeInTheDocument();
    });
  });

  it('triggers manual audit, shows centered progress modal, runs ui audit and closes modal automatically', async () => {
    let resolveUiAudit;
    const mockUiRunner = vi.fn(({ onProgress }) => {
      onProgress?.({
        stage: 'ui',
        message: 'Testando "Cursos" (1/2)...',
        completed: 1,
        total: 2,
        sections: [{ id: 'courses', label: 'Cursos', status: 'ok', duration_ms: 120, buttons_tested: 2 }],
      });
      return new Promise((resolve) => {
        resolveUiAudit = resolve;
      });
    });

    render(
      <ToastProvider>
        <CourseHealthAuditPanel uiAuditRunner={mockUiRunner} />
      </ToastProvider>
    );

    await waitFor(() => expect(screen.getByTestId('audit-history-row-42')).toBeInTheDocument());

    fireEvent.click(screen.getByTestId('run-course-audit-btn'));

    // Pop-up centralizado deve abrir enquanto está auditando, com cronômetro visível
    await waitFor(() => {
      expect(screen.getByTestId('audit-progress-modal')).toBeInTheDocument();
      expect(screen.getByTestId('audit-progress-timer')).toBeInTheDocument();
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/course-audit/run',
        expect.objectContaining({ method: 'POST' })
      );
      expect(mockUiRunner).toHaveBeenCalledTimes(1);
    });

    // Finaliza a varredura de UI e verifica que o modal fecha automaticamente e mostra relatório
    resolveUiAudit({
      total_sections: 1,
      passed_sections: 1,
      failed_sections: 0,
      total_buttons_tested: 2,
      duration_ms: 210,
      sections: [
        { id: 'courses', label: 'Cursos', status: 'ok', duration_ms: 210, buttons_tested: 2, tested_buttons: ['Todos', 'Em andamento'], api_errors: [], js_errors: [] },
      ],
    });

    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: writeTextMock },
      configurable: true,
    });

    await waitFor(() => {
      expect(screen.queryByTestId('audit-progress-modal')).not.toBeInTheDocument();
      expect(screen.getByTestId('ui-audit-results-section')).toBeInTheDocument();
      expect(screen.getByTestId('ui-audit-row-courses')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId('copy-ui-audit-report-btn'));
    await waitFor(() => {
      expect(writeTextMock).toHaveBeenCalledTimes(1);
      expect(writeTextMock.mock.calls[0][0]).toContain('AUDITORIA DE TELAS & BOTÕES DA BARRA LATERAL');
      expect(writeTextMock.mock.calls[0][0]).toContain('Cursos');
    });

    fireEvent.click(screen.getByTestId('delete-audit-btn-42'));
    expect(screen.getByTestId('audit-delete-confirm-modal')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('confirm-delete-audit-btn'));

    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/v1/course-audit/history/42',
        expect.objectContaining({ method: 'DELETE' })
      );
    });
  });
});
