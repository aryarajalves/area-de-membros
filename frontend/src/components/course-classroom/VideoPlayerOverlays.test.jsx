import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import VideoPlayerOverlays from './VideoPlayerOverlays';

describe('VideoPlayerOverlays Component', () => {
  it('renders loading spinner and transition poster when isLoading is true', () => {
    render(
      <VideoPlayerOverlays
        isLoading={true}
        isBuffering={false}
        poster="https://b2.com/poster.jpg"
        hasError={false}
        isPlaying={false}
        togglePlay={vi.fn()}
        handleRetry={vi.fn()}
      />
    );

    expect(screen.getByTestId('video-loading-spinner')).toBeInTheDocument();
    expect(screen.getByTestId('video-poster-transition')).toBeInTheDocument();
    expect(screen.getByText('Carregando aula...')).toBeInTheDocument();
  });

  it('renders buffering message when isBuffering is true', () => {
    render(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={true}
        poster={null}
        hasError={false}
        isPlaying={true}
        togglePlay={vi.fn()}
        handleRetry={vi.fn()}
      />
    );

    expect(screen.getByTestId('video-loading-spinner')).toBeInTheDocument();
    expect(screen.getByText('Carregando vídeo...')).toBeInTheDocument();
    expect(screen.getByText('Baixando dados de transmissão, aguarde...')).toBeInTheDocument();
  });

  it('renders big play button when paused and ready, triggering togglePlay on click', () => {
    const togglePlay = vi.fn();
    render(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={false}
        poster="https://b2.com/poster.jpg"
        hasError={false}
        isPlaying={false}
        togglePlay={togglePlay}
        handleRetry={vi.fn()}
      />
    );

    const playBtn = screen.getByTestId('video-big-play-btn');
    expect(playBtn).toBeInTheDocument();
    fireEvent.click(playBtn);
    expect(togglePlay).toHaveBeenCalledTimes(1);
  });

  it('renders error overlay when hasError is true and calls handleRetry on click', () => {
    const handleRetry = vi.fn();
    render(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={false}
        poster={null}
        hasError={true}
        isPlaying={false}
        togglePlay={vi.fn()}
        handleRetry={handleRetry}
      />
    );

    expect(screen.getByTestId('video-error-screen')).toBeInTheDocument();
    expect(screen.getByText('Falha ao carregar o vídeo')).toBeInTheDocument();
    const retryBtn = screen.getByText('Tentar Novamente');
    fireEvent.click(retryBtn);
    expect(handleRetry).toHaveBeenCalledTimes(1);
  });

  it('renders reconnect and safe-proxy buttons when isBuffering and isStalledTooLong are true', () => {
    const handleRetry = vi.fn();
    const onSwitchToProxy = vi.fn();
    render(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={true}
        isStalledTooLong={true}
        poster={null}
        hasError={false}
        isPlaying={false}
        togglePlay={vi.fn()}
        handleRetry={handleRetry}
        isUsingProxyFallback={false}
        onSwitchToProxy={onSwitchToProxy}
      />
    );

    const reconnectBtn = screen.getByTestId('video-stalled-reconnect-btn');
    expect(reconnectBtn).toBeInTheDocument();
    expect(reconnectBtn).toHaveTextContent('Reconectar Vídeo');
    fireEvent.click(reconnectBtn);
    expect(handleRetry).toHaveBeenCalledTimes(1);

    const proxyBtn = screen.getByTestId('video-switch-proxy-btn');
    expect(proxyBtn).toBeInTheDocument();
    expect(proxyBtn).toHaveTextContent('Usar Rota Segura');
    fireEvent.click(proxyBtn);
    expect(onSwitchToProxy).toHaveBeenCalledTimes(1);
  });

  it('renders corporate network diagnosis alert and active proxy badge on error screen', () => {
    const onSwitchToProxy = vi.fn();
    const { rerender } = render(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={false}
        poster={null}
        hasError={true}
        isPlaying={false}
        togglePlay={vi.fn()}
        handleRetry={vi.fn()}
        networkDiagnosis="corporate_block"
        isUsingProxyFallback={false}
        onSwitchToProxy={onSwitchToProxy}
      />
    );

    const alertBox = screen.getByTestId('video-network-diagnosis-alert');
    expect(alertBox).toBeInTheDocument();
    expect(alertBox).toHaveTextContent(/bloqueio de rede corporativa/i);

    const switchBtn = screen.getByTestId('video-switch-proxy-btn');
    fireEvent.click(switchBtn);
    expect(onSwitchToProxy).toHaveBeenCalledTimes(1);

    rerender(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={false}
        poster={null}
        hasError={true}
        isPlaying={false}
        togglePlay={vi.fn()}
        handleRetry={vi.fn()}
        networkDiagnosis="corporate_block"
        isUsingProxyFallback={true}
        onSwitchToProxy={onSwitchToProxy}
      />
    );

    expect(screen.getByTestId('video-proxy-active-badge')).toHaveTextContent('Rota Segura Ativa');
    expect(screen.queryByTestId('video-switch-proxy-btn')).not.toBeInTheDocument();
  });

  it('exibe overlay amigável de upload em andamento e oculta tela de erro enquanto isUploading é true', () => {
    render(
      <VideoPlayerOverlays
        isLoading={false}
        isBuffering={false}
        isUploading={true}
        poster={null}
        hasError={true}
        isPlaying={false}
        togglePlay={vi.fn()}
        handleRetry={vi.fn()}
      />
    );

    expect(screen.getByTestId('video-uploading-overlay')).toBeInTheDocument();
    expect(screen.getByText('Enviando vídeo para a nuvem...')).toBeInTheDocument();
    expect(screen.queryByTestId('video-error-screen')).not.toBeInTheDocument();
    expect(screen.queryByTestId('video-big-play-btn')).not.toBeInTheDocument();
  });
});
