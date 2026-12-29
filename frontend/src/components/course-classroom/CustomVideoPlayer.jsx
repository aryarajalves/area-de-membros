import React from 'react';
import VideoControls from './VideoControls';
import VideoChaptersDrawer from './VideoChaptersDrawer';
import VideoPlayerOverlays from './VideoPlayerOverlays';
import VideoWatermark from './VideoWatermark';
import NextLessonAutoPlayOverlay from './NextLessonAutoPlayOverlay';
import { useCustomVideoPlayer } from './useCustomVideoPlayer';

const EMPTY_CHAPTERS = [];

export default function CustomVideoPlayer({
  src,
  poster,
  title,
  lessonDuration,
  chapters = EMPTY_CHAPTERS,
  isTheaterMode = false,
  onToggleTheaterMode,
  userPlaybackRate = null,
  watermarkEnabled = true,
  nextLesson = null,
  onPlayNextLesson = null,
  autoPlay = false,
  autoplayEnabled = true,
  isNextPart = false,
  partProgressLabel = null
}) {
  const {
    videoRef,
    containerRef,
    progressBarRef,
    effectiveVideoSrc,
    isUsingProxyFallback,
    networkDiagnosis,
    switchToProxyFallback,
    handleRetry,
    handleVideoError,
    markPlaybackHealthy,
    isStalledTooLong,
    isUploading,
    activeChapters,
    isPlaying,
    setIsPlaying,
    currentTime,
    effectiveDuration,
    progressPercentage,
    bufferedPercentage,
    remainingSeconds,
    volume,
    isMuted,
    isFullscreen,
    showControls,
    setShowControls,
    isScrubbing,
    isLoading,
    setIsLoading,
    isBuffering,
    setIsBuffering,
    hasError,
    isChaptersDrawerOpen,
    setIsChaptersDrawerOpen,
    showAutoPlayOverlay,
    setShowAutoPlayOverlay,
    autoAdvanceOverlay,
    setAutoAdvanceOverlay,
    playbackRate,
    handleLoadedMetadata,
    handlePlaybackRateChange,
    updateBuffered,
    handleTimeUpdate,
    togglePlay,
    handleSkipBackward10,
    handleSkipForward10,
    handleProgressBarMouseDown,
    toggleMute,
    handleVolumeChange,
    toggleFullscreen,
    resetHideControlsTimer,
    seekToSeconds,
  } = useCustomVideoPlayer({
    src,
    title,
    lessonDuration,
    chapters,
    onToggleTheaterMode,
    userPlaybackRate,
    autoPlay,
  });

  return (
    <div
      ref={containerRef}
      onMouseMove={resetHideControlsTimer}
      onMouseEnter={() => setShowControls(true)}
      onContextMenu={(e) => e.preventDefault()}
      style={{ position: 'relative', width: '100%', height: '100%', backgroundColor: '#000000', display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}
      data-testid="custom-video-player-container"
    >
      <video
        ref={videoRef}
        key={isUploading ? 'uploading-placeholder' : effectiveVideoSrc}
        src={isUploading ? undefined : effectiveVideoSrc}
        preload="auto"
        playsInline
        autoPlay={autoPlay}
        poster={poster || undefined}
        controlsList="nodownload"
        onContextMenu={(e) => e.preventDefault()}
        onLoadedMetadata={handleLoadedMetadata}
        onLoadedData={() => { setIsLoading(false); updateBuffered(); }}
        onTimeUpdate={handleTimeUpdate}
        onLoadStart={() => setIsBuffering(false)}
        onWaiting={() => setIsBuffering(true)}
        onSeeking={() => setIsBuffering(true)}
        onSeeked={() => { setIsBuffering(false); updateBuffered(); }}
        onStalled={() => { if (isPlaying) setIsBuffering(true); }}
        onProgress={updateBuffered}
        onCanPlay={() => { setIsLoading(false); setIsBuffering(false); updateBuffered(); }}
        onCanPlayThrough={() => { setIsLoading(false); setIsBuffering(false); updateBuffered(); }}
        onPlaying={() => { setIsLoading(false); setIsBuffering(false); setIsPlaying(true); markPlaybackHealthy(); }}
        onPause={() => { setIsPlaying(false); setIsBuffering(false); }}
        onEnded={() => {
          setIsPlaying(false);
          setIsBuffering(false);
          const saved = typeof window !== 'undefined' ? localStorage.getItem('area_de_membros_autoplay_enabled') : null;
          const isAutoplay = saved !== null ? saved !== 'false' : autoplayEnabled !== false;
          if (nextLesson && onPlayNextLesson && (isAutoplay || isNextPart)) {
            setAutoAdvanceOverlay(isAutoplay);
            setShowAutoPlayOverlay(true);
          }
        }}
        onError={handleVideoError}
        onClick={togglePlay}
        style={{ width: '100%', height: '100%', objectFit: 'contain', cursor: 'pointer' }}
        data-testid="lesson-html5-video"
      >
        Seu navegador não suporta a reprodução deste vídeo.
      </video>

      {/* Marca d'Água Dinâmica Anti-Pirataria Flutuante */}
      {watermarkEnabled !== false && <VideoWatermark />}

      {/* Card Regressivo de Próxima Aula estilo Netflix */}
      {showAutoPlayOverlay && nextLesson && (
        <NextLessonAutoPlayOverlay
          nextLesson={nextLesson}
          isNextPart={isNextPart}
          autoAdvance={autoAdvanceOverlay}
          partProgressLabel={partProgressLabel}
          onPlayNext={() => {
            setShowAutoPlayOverlay(false);
            onPlayNextLesson?.();
          }}
          onCancel={() => setShowAutoPlayOverlay(false)}
        />
      )}

      {/* Overlays do Player (Poster de transição, Loading, Buffering, Play central e Erro) */}
      <VideoPlayerOverlays
        isLoading={isLoading}
        isBuffering={isBuffering}
        isUploading={isUploading}
        isStalledTooLong={isStalledTooLong}
        poster={poster}
        hasError={hasError}
        isPlaying={isPlaying}
        togglePlay={togglePlay}
        handleRetry={handleRetry}
        networkDiagnosis={networkDiagnosis}
        isUsingProxyFallback={isUsingProxyFallback}
        onSwitchToProxy={switchToProxyFallback}
      />

      {/* Controles do Player Modularizados */}
      <VideoControls
        showControls={showControls}
        isPlaying={isPlaying}
        isScrubbing={isScrubbing}
        currentTime={currentTime}
        effectiveDuration={effectiveDuration}
        progressPercentage={progressPercentage}
        bufferedPercentage={bufferedPercentage}
        remainingSeconds={remainingSeconds}
        volume={volume}
        isMuted={isMuted}
        isFullscreen={isFullscreen}
        progressBarRef={progressBarRef}
        togglePlay={togglePlay}
        handleSkipBackward10={handleSkipBackward10}
        handleSkipForward10={handleSkipForward10}
        handleProgressBarMouseDown={handleProgressBarMouseDown}
        toggleMute={toggleMute}
        handleVolumeChange={handleVolumeChange}
        toggleFullscreen={toggleFullscreen}
        chapters={activeChapters}
        onSeekToSeconds={seekToSeconds}
        onToggleChaptersDrawer={() => setIsChaptersDrawerOpen((prev) => !prev)}
        isChaptersDrawerOpen={isChaptersDrawerOpen}
        playbackRate={playbackRate}
        onPlaybackRateChange={handlePlaybackRateChange}
        isTheaterMode={isTheaterMode}
        onToggleTheaterMode={onToggleTheaterMode}
      />

      {/* Menu / Drawer Lateral de Capítulos do Vídeo (estilo YouTube) */}
      <VideoChaptersDrawer
        chapters={activeChapters}
        currentTime={currentTime}
        effectiveDuration={effectiveDuration}
        onSeekToSeconds={seekToSeconds}
        isOpen={isChaptersDrawerOpen}
        onClose={() => setIsChaptersDrawerOpen(false)}
      />
    </div>
  );
}
