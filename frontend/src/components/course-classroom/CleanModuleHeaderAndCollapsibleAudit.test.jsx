import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ModuleTimelineSidebar from './ModuleTimelineSidebar';
import SuperAdminLessonAuditFilterBar, { useSuperAdminLessonAudit } from './SuperAdminLessonAuditFilterBar';
import { buildClientLessonAudit } from './lessonAuditUtils';
import { ToastProvider } from '../../context/ToastContext';

describe('Item 2 - Limpeza do Cabeçalho dos Módulos e Filtros Super Admin Retrátil', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  const sampleModules = [
    {
      id: 1,
      title: 'Módulo 1 - Comece Aqui',
      lessons: [
        { id: 101, title: 'Aula 01', duration: '10:00' },
        { id: 102, title: 'Aula 02', duration: '15:00' }
      ]
    }
  ];

  it('exibe o subtítulo limpo no formato X/Y aulas e não exibe o texto Fechado (clique para abrir)', () => {
    render(
      <ModuleTimelineSidebar
        courseId={1}
        modules={sampleModules}
        selectedModule={sampleModules[0]}
        activeLesson={sampleModules[0].lessons[0]}
        completedLessonIds={[101]}
        totalLessonsCount={2}
        isManager={false}
      />
    );

    // Deve exibir 1/2 aulas (pois aula 101 está em completedLessonIds)
    expect(screen.getByText('1/2 aulas')).toBeInTheDocument();

    // NÃO deve conter o texto redundante
    expect(screen.queryByText(/Fechado \(clique para abrir\)/i)).not.toBeInTheDocument();
  });

  it('permite recolher e expandir o card de Filtros Super Admin', () => {
    render(
      <ToastProvider>
        <SuperAdminLessonAuditFilterBar
          isSuperAdmin={true}
          courseId={1}
          activeFilter="all"
          onSelectFilter={vi.fn()}
          counts={{ all: 5, any_issue: 2, unoptimized_video: 1 }}
          unoptimizedItems={[{ mod: sampleModules[0], lesson: sampleModules[0].lessons[0] }]}
        />
      </ToastProvider>
    );

    // Inicialmente expandido: botão de Otimizar em Fila está visível
    expect(screen.getByTestId('superadmin-open-batch-opt-modal-btn')).toBeInTheDocument();

    const collapseBtn = screen.getByTestId('superadmin-audit-toggle-collapse-btn');
    expect(collapseBtn).toBeInTheDocument();

    // Clica para recolher
    fireEvent.click(collapseBtn);

    // O botão interno deve ficar oculto
    expect(screen.queryByTestId('superadmin-open-batch-opt-modal-btn')).not.toBeInTheDocument();

    // Clica novamente para expandir
    fireEvent.click(collapseBtn);
    expect(screen.getByTestId('superadmin-open-batch-opt-modal-btn')).toBeInTheDocument();
  });

  it('exibe o chip Sem RAG separado de Qualquer Pendência e permite filtrar aulas sem RAG', () => {
    const onSelectFilter = vi.fn();
    render(
      <ToastProvider>
        <SuperAdminLessonAuditFilterBar
          isSuperAdmin={true}
          courseId={1}
          activeFilter="all"
          onSelectFilter={onSelectFilter}
          counts={{ all: 5, any_issue: 0, missing_rag: 3 }}
        />
      </ToastProvider>
    );

    const ragBtn = screen.getByTestId('superadmin-filter-btn-missing_rag');
    expect(ragBtn).toBeInTheDocument();
    expect(ragBtn).toHaveTextContent('Sem RAG');
    expect(ragBtn).toHaveTextContent('3');

    fireEvent.click(ragBtn);
    expect(onSelectFilter).toHaveBeenCalledWith('missing_rag');

    const auditOnlyNoRag = buildClientLessonAudit(
      {
        id: 50,
        title: 'Aula Completa Sem Vetor RAG',
        description: 'Descrição longa o suficiente para passar na validação de 25 caracteres.',
        thumbnail_url: 'https://cdn.exemplo.com/thumb.jpg',
        content_type: 'video',
        video_url: 'https://cdn.exemplo.com/video.mp4',
        is_optimized: true,
        has_chapters: true
      },
      {
        missing_description: false,
        missing_thumbnail: false,
        unoptimized_video: false,
        missing_chapters: false,
        bad_title: false,
        missing_rag: true,
        rag_chunks_count: 0
      }
    );
    expect(auditOnlyNoRag.missing_rag).toBe(true);
    expect(auditOnlyNoRag.any_issue).toBe(false);
  });

  it('recarrega a auditoria Super Admin automaticamente ao receber evento lesson-rag-updated', async () => {
    let auditCalls = 0;
    global.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes('/superadmin-audit')) {
        auditCalls += 1;
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            lessons: {
              101: { missing_rag: auditCalls === 1, rag_chunks_count: auditCalls === 1 ? 0 : 10 }
            }
          })
        });
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
    });

    function AuditHarness() {
      const { counts } = useSuperAdminLessonAudit(1, sampleModules, { role: 'superadmin' });
      return <span data-testid="rag-count-val">{counts.missing_rag}</span>;
    }

    render(<AuditHarness />);
    await waitFor(() => expect(screen.getByTestId('rag-count-val')).toHaveTextContent('1'));

    window.dispatchEvent(new CustomEvent('lesson-rag-updated', { detail: { lessonId: 101 } }));
    await waitFor(() => expect(screen.getByTestId('rag-count-val')).toHaveTextContent('0'));
  });

  it('exibe o chip Sem Mapa Mental e exige mapa em todas as partes da aula', () => {
    const onSelectFilter = vi.fn();
    render(
      <ToastProvider>
        <SuperAdminLessonAuditFilterBar
          isSuperAdmin={true}
          courseId={1}
          activeFilter="all"
          onSelectFilter={onSelectFilter}
          counts={{ all: 5, any_issue: 0, missing_mindmap: 4 }}
        />
      </ToastProvider>
    );

    const mmBtn = screen.getByTestId('superadmin-filter-btn-missing_mindmap');
    expect(mmBtn).toBeInTheDocument();
    expect(mmBtn).toHaveTextContent('Sem Mapa Mental');
    expect(mmBtn).toHaveTextContent('4');

    fireEvent.click(mmBtn);
    expect(onSelectFilter).toHaveBeenCalledWith('missing_mindmap');

    const partialLesson = {
      id: 77,
      content_type: 'video',
      videos: [{ id: 1 }, { id: 2 }, { id: 3 }],
      attachments: [{ id: 9, video_id: 1, file_type: 'html', title: 'Mapa Mental P1', file_url: 'p1.html' }]
    };
    expect(buildClientLessonAudit(partialLesson).missing_mindmap).toBe(true);

    const completeLesson = {
      ...partialLesson,
      attachments: [
        { id: 9, video_id: 1, file_type: 'html', title: 'Mapa Mental P1', file_url: 'p1.html' },
        { id: 10, video_id: 2, file_type: 'html', title: 'Mapa Mental P2', file_url: 'p2.html' },
        { id: 11, video_id: 3, file_type: 'html', title: 'Mapa Mental P3', file_url: 'p3.html' }
      ]
    };
    expect(buildClientLessonAudit(completeLesson).missing_mindmap).toBe(false);
  });

  it('exibe o chip Minutagem Antiga e identifica partes sem segments reais do Whisper', () => {
    const onSelectFilter = vi.fn();
    render(
      <ToastProvider>
        <SuperAdminLessonAuditFilterBar
          isSuperAdmin={true}
          courseId={1}
          activeFilter="all"
          onSelectFilter={onSelectFilter}
          counts={{ all: 5, any_issue: 0, missing_exact_timestamps: 2 }}
        />
      </ToastProvider>
    );

    const tsBtn = screen.getByTestId('superadmin-filter-btn-missing_exact_timestamps');
    expect(tsBtn).toBeInTheDocument();
    expect(tsBtn).toHaveTextContent('Minutagem Antiga');
    expect(tsBtn).toHaveTextContent('2');

    fireEvent.click(tsBtn);
    expect(onSelectFilter).toHaveBeenCalledWith('missing_exact_timestamps');

    const mixedLesson = {
      id: 88,
      content_type: 'video',
      videos: [
        { id: 1, summary_data_json: JSON.stringify({ segments: [{ start: 0, text: 'Oi' }] }) },
        { id: 2, summary_data_json: null }
      ]
    };
    expect(buildClientLessonAudit(mixedLesson).missing_exact_timestamps).toBe(true);

    const exactLesson = {
      ...mixedLesson,
      videos: [
        { id: 1, summary_data_json: JSON.stringify({ segments: [{ start: 0, text: 'Oi' }] }) },
        { id: 2, summary_data_json: JSON.stringify({ segments: [{ start: 0, text: 'Tchau' }] }) }
      ]
    };
    expect(buildClientLessonAudit(exactLesson).missing_exact_timestamps).toBe(false);
  });
});
