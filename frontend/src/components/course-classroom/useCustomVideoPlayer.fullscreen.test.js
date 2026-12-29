import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useCustomVideoPlayer } from './useCustomVideoPlayer';

describe('useCustomVideoPlayer - Fullscreen & Landscape Orientation (Mobile/Tablet/iOS)', () => {
  const originalOrientation = screen.orientation;

  beforeEach(() => {
    vi.restoreAllMocks();
    Object.defineProperty(document, 'fullscreenElement', { value: null, configurable: true });
  });

  afterEach(() => {
    Object.defineProperty(screen, 'orientation', { value: originalOrientation, configurable: true });
    Object.defineProperty(document, 'fullscreenElement', { value: null, configurable: true });
  });

  it('trava orientação em landscape ao entrar em tela cheia e destrava ao sair', async () => {
    const lockMock = vi.fn().mockResolvedValue(undefined);
    const unlockMock = vi.fn();
    Object.defineProperty(screen, 'orientation', {
      value: { lock: lockMock, unlock: unlockMock },
      configurable: true,
    });

    const requestFullscreen = vi.fn().mockResolvedValue(undefined);
    const exitFullscreen = vi.fn().mockResolvedValue(undefined);
    document.exitFullscreen = exitFullscreen;

    const { result } = renderHook(() =>
      useCustomVideoPlayer({ src: 'https://cdn.example.com/aula.mp4', title: 'Aula 1' })
    );

    result.current.containerRef.current = { requestFullscreen };

    await act(async () => {
      result.current.toggleFullscreen();
      await Promise.resolve();
    });

    expect(requestFullscreen).toHaveBeenCalledTimes(1);
    expect(lockMock).toHaveBeenCalledWith('landscape');

    // Simula estar em fullscreen e sair
    Object.defineProperty(document, 'fullscreenElement', {
      value: result.current.containerRef.current,
      configurable: true,
    });

    await act(async () => {
      result.current.toggleFullscreen();
      await Promise.resolve();
    });

    expect(exitFullscreen).toHaveBeenCalledTimes(1);
    expect(unlockMock).toHaveBeenCalled();
  });

  it('usa fallback webkitEnterFullscreen no iOS Safari quando container não possui requestFullscreen', () => {
    const webkitEnterFullscreen = vi.fn();

    const { result } = renderHook(() =>
      useCustomVideoPlayer({ src: 'https://cdn.example.com/aula.mp4', title: 'Aula iOS' })
    );

    result.current.containerRef.current = {};
    result.current.videoRef.current = { webkitEnterFullscreen };

    act(() => {
      result.current.toggleFullscreen();
    });

    expect(webkitEnterFullscreen).toHaveBeenCalledTimes(1);
  });
});
