import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LessonPlayer from './LessonPlayer';

vi.mock('../../context/ToastContext', () => ({
  useToast: () => ({ addToast: vi.fn() }),
}));

vi.mock('./LessonVideoElement', () => ({
  default: () => <div data-testid="mock-video-element" />,
}));

vi.mock('./LessonOverviewTab', () => ({ default: () => <div /> }));
vi.mock('./LessonAiTranscriptionTab', () => ({ default: () => <div /> }));
vi.mock('./LessonNotes', () => ({ default: () => <div /> }));
vi.mock('./LessonComments', () => ({ default: () => <div /> }));
vi.mock('./LessonActionToolbar', () => ({ default: () => <div /> }));
vi.mock('../tutor-ia/TutorChatTab', () => ({ default: () => <div /> }));

describe('Regressão: Anexos sem video_id em aulas multi-partes', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ items: [], total: 0 }),
    });
  });

  it('exibe na Parte 1 anexos legados/órfãos (video_id null) para não ficarem invisíveis nem divergirem da timeline', () => {
    const lesson = {
      id: 77,
      module_id: 5,
      title: 'A Influência do Sol nos Signos',
      content_type: 'video',
      videos: [
        { id: 101, language: 'pt', language_label: 'Português', title: 'Parte 1', video_url: 'https://cdn/p1.mp4', order_index: 0 },
        { id: 102, language: 'pt', language_label: 'Português', title: 'Parte 2', video_url: 'https://cdn/p2.mp4', order_index: 1 },
      ],
      attachments: [
        { id: 1, title: 'Sol nos Signos.pdf', file_url: 'https://cdn/sol.pdf', file_type: 'pdf', video_id: 101 },
        { id: 2, title: 'Anexo Geral Legado.pdf', file_url: 'https://cdn/legado.pdf', file_type: 'pdf', video_id: null },
      ],
    };

    render(
      <LessonPlayer
        lesson={lesson}
        courseId={10}
        moduleId={5}
        currentUser={{ id: 1, role: 'superadmin', email: 'admin@test.com' }}
        isManager={true}
      />
    );

    // Abre a aba Materiais Complementares na Parte 1
    fireEvent.click(screen.getByText(/Materiais Complementares/i));

    // Ambos os anexos devem estar visíveis na Parte 1 (1 da Parte 1 + 1 legado sem video_id)
    expect(screen.getByText('Sol nos Signos.pdf')).toBeInTheDocument();
    expect(screen.getByText('Anexo Geral Legado.pdf')).toBeInTheDocument();
  });
});
