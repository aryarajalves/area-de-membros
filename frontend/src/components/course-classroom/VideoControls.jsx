import React, { useState } from 'react';
import {
  Play,
  Pause,
  RotateCcw,
  RotateCw,
  Volume2,
  VolumeX,
  Maximize,
  Minimize,
  Bookmark,
  Gauge,
  Tv
} from 'lucide-react';
import PlaybackRateMenu from './PlaybackRateMenu';
import { formatSecondsToTimer } from './lessonUtils';
import VideoChaptersTrack from './VideoChaptersTrack';
import './video-controls.css';

export default function VideoControls({
  showControls,
  isPlaying,
  isScrubbing,
  currentTime,
  effectiveDuration,
  progressPercentage,
  bufferedPercentage = 0,
  remainingSeconds,
  volume,
  isMuted,
  isFullscreen,
  progressBarRef,
  togglePlay,
  handleSkipBackward10,
  handleSkipForward10,
  handleProgressBarMouseDown,
  toggleMute,
  handleVolumeChange,
  toggleFullscreen,
  chapters = [],
  onSeekToSeconds,
  onToggleChaptersDrawer,
  isChaptersDrawerOpen = false,
  playbackRate = 1,
  onPlaybackRateChange,
  isTheaterMode = false,
  onToggleTheaterMode
}) {
  const [hoveredChapter, setHoveredChapter] = useState(null);
  const hasChapters = Array.isArray(chapters) && chapters.length > 0;

  // Capítulo atualmente sendo reproduzido
  const activeChapter = hasChapters
    ? [...chapters].sort((a, b) => (a.seconds || 0) - (b.seconds || 0)).filter((c) => (c.seconds || 0) <= currentTime).pop()
    : null;
  return (
    <div
      className="video-controls-bar"
      style={{
        position: 'absolute',
        bottom: 0,
        left: 0,
        right: 0,
        background: 'linear-gradient(to top, rgba(0,0,0,0.85) 0%, rgba(0,0,0,0.4) 70%, transparent 100%)',
        padding: '12px 16px 8px',
        opacity: showControls || !isPlaying ? 1 : 0,
        transition: 'opacity 0.25s ease',
        pointerEvents: showControls || !isPlaying ? 'auto' : 'none',
        zIndex: 15
      }}
      data-testid="custom-video-controls"
    >
      {/* Barra de Progresso Interativa (Scrubbing / Seeking) */}
      <div
        ref={progressBarRef}
        onMouseDown={handleProgressBarMouseDown}
        title="Clique ou arraste para avançar ou voltar no vídeo"
        style={{
          position: 'relative',
          width: '100%',
          height: '14px',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          marginBottom: '8px'
        }}
        data-testid="video-progress-bar-container"
      >
        {/* Tooltip de Pré-visualização do Capítulo ao passar o mouse */}
        {hoveredChapter && (
          <div
            style={{
              position: 'absolute',
              bottom: '22px',
              left: `${Math.min(90, Math.max(10, ((hoveredChapter.startSec || 0) / (effectiveDuration || 1)) * 100))}%`,
              transform: 'translateX(-50%)',
              backgroundColor: 'rgba(9, 13, 22, 0.95)',
              border: '1px solid rgba(59, 130, 246, 0.4)',
              color: '#ffffff',
              padding: '4px 10px',
              borderRadius: '6px',
              fontSize: '11.5px',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              pointerEvents: 'none',
              boxShadow: '0 4px 12px rgba(0,0,0,0.6)',
              zIndex: 30,
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
            data-testid="video-chapter-hover-tooltip"
          >
            <span style={{ color: '#60a5fa' }}>{hoveredChapter.time}</span>
            <span>•</span>
            <span>{hoveredChapter.title}</span>
          </div>
        )}

        {/* Trilho Fundo (ou Trilha de Capítulos estilo YouTube) */}
        <div
          style={{
            position: 'relative',
            width: '100%',
            height: '5px',
            backgroundColor: hasChapters ? 'transparent' : 'rgba(255, 255, 255, 0.2)',
            borderRadius: '999px',
            overflow: hasChapters ? 'visible' : 'hidden'
          }}
        >
          {/* Se houver capítulos gerados por IA, renderiza a trilha segmentada estilo YouTube */}
          {hasChapters ? (
            <VideoChaptersTrack
              chapters={chapters}
              effectiveDuration={effectiveDuration}
              currentTime={currentTime}
              onSeekToSeconds={onSeekToSeconds}
              hoveredChapter={hoveredChapter}
              setHoveredChapter={setHoveredChapter}
            />
          ) : (
            <>
              {/* Barra de Buffer (Progresso de Download à frente) */}
              <div
                style={{
                  position: 'absolute',
                  top: 0,
                  bottom: 0,
                  left: 0,
                  width: `${Math.min(100, Math.max(0, bufferedPercentage))}%`,
                  backgroundColor: 'rgba(255, 255, 255, 0.45)',
                  borderRadius: '999px',
                  transition: 'width 0.2s ease',
                  zIndex: 1
                }}
                data-testid="video-buffered-bar"
              />

              {/* Barra Preenchida (Progresso atual de reprodução) */}
              <div
                style={{
                  position: 'relative',
                  width: `${progressPercentage}%`,
                  height: '100%',
                  backgroundColor: '#3b82f6',
                  borderRadius: '999px',
                  transition: isScrubbing ? 'none' : 'width 0.1s linear',
                  zIndex: 2
                }}
                data-testid="video-progress-filled"
              />
            </>
          )}
        </div>

        {/* Marcador Circular (Thumb) */}
        <div
          style={{
            position: 'absolute',
            left: `calc(${progressPercentage}% - 6px)`,
            width: '12px',
            height: '12px',
            backgroundColor: '#ffffff',
            borderRadius: '50%',
            boxShadow: '0 0 6px rgba(0,0,0,0.5)',
            pointerEvents: 'none',
            transform: isScrubbing ? 'scale(1.25)' : 'scale(1)',
            transition: 'transform 0.1s ease',
            zIndex: 10
          }}
          data-testid="video-progress-thumb"
        />
      </div>

      {/* Linha de Botões e Informações de Tempo */}
      <div className="video-controls-row">
        {/* Lado Esquerdo: Play/Pause, -10s, +10s e Mostrador de Tempo e Tempo Restante */}
        <div className="video-controls-left">
          {/* Play/Pause */}
          <button
            type="button"
            onClick={togglePlay}
            title={isPlaying ? 'Pausar' : 'Reproduzir'}
            style={{
              background: 'none',
              border: 'none',
              color: '#ffffff',
              cursor: 'pointer',
              padding: '6px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center'
            }}
            data-testid="video-play-pause-btn"
          >
            {isPlaying ? <Pause size={20} fill="#ffffff" /> : <Play size={20} fill="#ffffff" />}
          </button>

          {/* Retroceder 10 segundos */}
          <button
            type="button"
            className="video-skip-btn"
            onClick={handleSkipBackward10}
            title="Retroceder 10 segundos"
            style={{
              background: 'none',
              border: 'none',
              color: '#ffffff',
              cursor: 'pointer',
              padding: '4px 6px',
              display: 'flex',
              alignItems: 'center',
              gap: '2px',
              fontSize: '11px',
              fontWeight: 600,
              borderRadius: '4px'
            }}
            data-testid="skip-backward-10-btn"
          >
            <RotateCcw size={16} />
            <span className="video-skip-label">-10s</span>
          </button>

          {/* Avançar 10 segundos */}
          <button
            type="button"
            className="video-skip-btn"
            onClick={handleSkipForward10}
            title="Avançar 10 segundos"
            style={{
              background: 'none',
              border: 'none',
              color: '#ffffff',
              cursor: 'pointer',
              padding: '4px 6px',
              display: 'flex',
              alignItems: 'center',
              gap: '2px',
              fontSize: '11px',
              fontWeight: 600,
              borderRadius: '4px'
            }}
            data-testid="skip-forward-10-btn"
          >
            <span className="video-skip-label">+10s</span>
            <RotateCw size={16} />
          </button>

          {/* Tempo Atual / Duração Total e Tempo Restante ("quanto está faltando") */}
          <div
            className="video-time-compact"
            style={{
              fontSize: '12px',
              color: '#e2e8f0',
              marginLeft: '6px',
              fontVariantNumeric: 'tabular-nums',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              whiteSpace: 'nowrap'
            }}
            data-testid="video-time-display"
          >
            <span>{formatSecondsToTimer(currentTime)}</span>
            <span style={{ color: '#94a3b8' }}>/</span>
            <span>{formatSecondsToTimer(effectiveDuration)}</span>
            <span
              className="video-ctrl-desktop-only"
              style={{
                backgroundColor: 'rgba(59, 130, 246, 0.25)',
                color: '#93c5fd',
                padding: '1px 6px',
                borderRadius: '4px',
                fontSize: '11px',
                fontWeight: 600,
                marginLeft: '4px'
              }}
              title="Tempo restante para o término do vídeo"
              data-testid="video-remaining-time"
            >
              Faltam {formatSecondsToTimer(remainingSeconds)}
            </span>

            {/* Badge do Capítulo Ativo (estilo YouTube ao lado do tempo) */}
            {activeChapter && (
              <button
                type="button"
                className="video-ctrl-desktop-only"
                onClick={onToggleChaptersDrawer}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                  backgroundColor: 'rgba(255, 255, 255, 0.1)',
                  color: '#f8fafc',
                  border: '1px solid rgba(255, 255, 255, 0.18)',
                  padding: '2px 8px',
                  borderRadius: '4px',
                  fontSize: '11px',
                  fontWeight: 600,
                  marginLeft: '4px',
                  cursor: 'pointer',
                  maxWidth: '180px',
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis'
                }}
                title="Clique para ver todos os capítulos"
                data-testid="video-active-chapter-badge"
              >
                <Bookmark size={11} color="#60a5fa" />
                <span data-testid="active-chapter-indicator" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{activeChapter.title}</span>
              </button>
            )}
          </div>
        </div>

        {/* Lado Direito: Capítulos, Volume e Tela Cheia */}
        <div className="video-controls-right">
          {/* Botão de Capítulos (se houver capítulos na aula) */}
          {hasChapters && (
            <button
              type="button"
              onClick={onToggleChaptersDrawer}
              title={isChaptersDrawerOpen ? 'Fechar Capítulos' : 'Ver Capítulos da Aula'}
              style={{
                background: isChaptersDrawerOpen ? 'rgba(59, 130, 246, 0.25)' : 'none',
                border: isChaptersDrawerOpen ? '1px solid rgba(59, 130, 246, 0.5)' : 'none',
                color: isChaptersDrawerOpen ? '#60a5fa' : '#ffffff',
                cursor: 'pointer',
                padding: '4px 6px',
                borderRadius: '6px',
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
                fontSize: '11.5px',
                fontWeight: 600
              }}
              data-testid="btn-toggle-video-chapters"
            >
              <Bookmark size={16} />
              <span style={{ display: 'none' }}>Capítulos</span>
            </button>
          )}

          {/* Controle de Volume */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
            <button
              type="button"
              onClick={toggleMute}
              title={isMuted ? 'Desmutar' : 'Mutar'}
              style={{ background: 'none', border: 'none', color: '#ffffff', cursor: 'pointer', padding: '4px' }}
              data-testid="video-mute-btn"
            >
              {isMuted || volume === 0 ? <VolumeX size={18} /> : <Volume2 size={18} />}
            </button>
            <input
              type="range"
              className="video-ctrl-desktop-only"
              min="0"
              max="1"
              step="0.05"
              value={isMuted ? 0 : volume}
              onChange={handleVolumeChange}
              style={{ width: '55px', height: '4px', accentColor: '#3b82f6', cursor: 'pointer' }}
              title="Ajustar Volume"
              data-testid="video-volume-slider"
            />
          </div>

          {/* Seletor de Velocidade de Reprodução Modularizado */}
          <PlaybackRateMenu
            playbackRate={playbackRate}
            onPlaybackRateChange={onPlaybackRateChange}
          />

          {/* Botão Modo Teatro (Player Expandido) */}
          {onToggleTheaterMode && (
            <button
              type="button"
              className="video-ctrl-desktop-only"
              onClick={onToggleTheaterMode}
              title={isTheaterMode ? 'Sair do Modo Teatro (T)' : 'Modo Teatro (T)'}
              style={{
                background: isTheaterMode ? 'rgba(59, 130, 246, 0.25)' : 'none',
                border: isTheaterMode ? '1px solid rgba(59, 130, 246, 0.5)' : 'none',
                color: isTheaterMode ? '#60a5fa' : '#ffffff',
                cursor: 'pointer',
                padding: '4px 6px',
                borderRadius: '6px',
                display: 'flex',
                alignItems: 'center',
                transition: 'all 0.15s ease'
              }}
              data-testid="video-theater-mode-btn"
            >
              <Tv size={17} />
            </button>
          )}

          {/* Botão Tela Cheia */}
          <button
            type="button"
            className="video-fullscreen-btn"
            onClick={toggleFullscreen}
            title={isFullscreen ? 'Sair da Tela Cheia' : 'Tela Cheia'}
            style={{ background: 'none', border: 'none', color: '#ffffff', cursor: 'pointer', padding: '4px', display: 'flex', alignItems: 'center' }}
            data-testid="video-fullscreen-btn"
          >
            {isFullscreen ? <Minimize size={18} /> : <Maximize size={18} />}
          </button>
        </div>
      </div>
    </div>
  );
}
