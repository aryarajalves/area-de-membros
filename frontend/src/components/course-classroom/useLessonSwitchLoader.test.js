import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useLessonSwitchLoader } from './useLessonSwitchLoader';

describe('useLessonSwitchLoader', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('fecha automaticamente o popup de troca de aula após o timeout máximo de 4 segundos mesmo se a rede travar', async () => {
    // Simula requisições que nunca respondem (rede travada)
    global.fetch = vi.fn(() => new Promise(() => {}));

    const { result, rerender } = renderHook(
      ({ lesson }) => useLessonSwitchLoader({ courseId: 1, moduleId: 2, lesson }),
      { initialProps: { lesson: { id: 10, module_id: 2 } } }
    );

    expect(result.current.isSwitchingLesson).toBe(false);

    // Troca para a aula 11 -> abre modal de carregamento
    rerender({ lesson: { id: 11, module_id: 2 } });
    expect(result.current.isSwitchingLesson).toBe(true);

    // Após 4000ms o safety timeout garante fechamento do modal
    await act(async () => {
      vi.advanceTimersByTime(4000);
    });
    expect(result.current.isSwitchingLesson).toBe(false);
  });

  it('lê contadores totais de anotações e comentários a partir da resposta paginada do servidor', async () => {
    vi.useRealTimers();
    global.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes('/notes?page=1&limit=1')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ items: [], total: 14, page: 1, limit: 1, total_pages: 14 })
        });
      }
      if (url.includes('/comments?page=1&limit=1')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ items: [], total: 32, page: 1, limit: 1, total_pages: 32 })
        });
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({ status: 'ready', full_transcript: 'Resumo ok' })
      });
    });

    const { result } = renderHook(() =>
      useLessonSwitchLoader({ courseId: 1, moduleId: 2, lesson: { id: 10, module_id: 2 } })
    );

    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.notesCount).toBe(14);
    expect(result.current.commentsCount).toBe(32);
    expect(result.current.isTranscriptionCompleted).toBe(true);
  });
});
