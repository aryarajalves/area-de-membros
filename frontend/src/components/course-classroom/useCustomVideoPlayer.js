import { useState, useRef, useEffect, useCallback } from 'react';
import { parseDurationToSeconds } from './lessonUtils';
import usePlayerKeyboardShortcuts from './usePlayerKeyboardShortcuts';
import { useVideoRetry } from './useVideoRetry';
import { savePlaybackRateApi } from '../../services/playerPreferencesApi';

const EMPTY_CHAPTERS = [];

/**
 * Hook que centraliza estados, reprodução, scrubbing, capítulos, volume,
 * fullscreen, retry e eventos globais de seek do CustomVideoPlayer.
 */
export function useCustomVideoPlayer({
  src,
  title,
  lessonDuration,
  chapters = EMPTY_CHAPTERS,
  onToggleTheaterMode,
  userPlaybackRate = null,
  autoPlay = false,
}) {
  const videoRef = useRef(null);
  const containerRef = useRef(null);
  const progressBarRef = useRef(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(1);
  const [playbackRate, setPlaybackRate] = useState(() => {
    if (typeof userPlaybackRate === 'number' && userPlaybackRate > 0) {
      return userPlaybackRate;
    }
    try {
      const savedRate = localStorage.getItem('area_de_membros_playback_rate');
      return savedRate ? parseFloat(savedRate) || 1 : 1;
    } catch {
      return 1;
    }
  });
  const [isMuted, setIsMuted] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showControls, setShowControls] = useState(true);
  const [isScrubbing, setIsScrubbing] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isBuffering, setIsBuffering] = useState(false);
  const [bufferedPercentage, setBufferedPercentage] = useState(0);
  const [hasError, setHasError] = useState(false);
  const [isChaptersDrawerOpen, setIsChaptersDrawerOpen] = useState(false);
  const [showAutoPlayOverlay, setShowAutoPlayOverlay] = useState(false);
  const [autoAdvanceOverlay, setAutoAdvanceOverlay] = useState(true);

  const hideControlsTimeoutRef = useRef(null);

  useEffect(() => {
    return () => {
      if (hideControlsTimeoutRef.current) clearTimeout(hideControlsTimeoutRef.current);
    };
  }, []);

  const {
    activeSrc,
    isUsingProxyFallback,
    networkDiagnosis,
    switchToProxyFallback,
    resetRetryState,
    handleRetry,
    handleVideoError,
    restorePositionIfPending,
    markPlaybackHealthy,
    isStalledTooLong,
    isUploading,
  } = useVideoRetry({
    src,
    title,
    videoRef,
    currentTime,
    isPlaying,
    isBuffering,
    setIsLoading,
    setIsBuffering,
    setHasError,
    setIsPlaying,
  });

  const effectiveVideoSrc = activeSrc || src;
  const fallbackDuration = parseDurationToSeconds(lessonDuration);

  const [activeChapters, setActiveChapters] = useState(chapters || EMPTY_CHAPTERS);
  useEffect(() => {
    if (chapters && chapters.length > 0) {
      setActiveChapters(chapters);
    }
  }, [chapters]);

  useEffect(() => {
    const handleChaptersLoaded = (e) => {
      if (Array.isArray(e?.detail?.chapters)) setActiveChapters(e.detail.chapters);
    };
    window.addEventListener('video-chapters-loaded', handleChaptersLoaded);
    return () => window.removeEventListener('video-chapters-loaded', handleChaptersLoaded);
  }, []);

  useEffect(() => {
    setIsLoading(true);
    setIsBuffering(false);
    setBufferedPercentage(0);
    setHasError(false);
    setCurrentTime(0);
    setDuration(fallbackDuration || 0);
    setShowAutoPlayOverlay(false);
    resetRetryState();

    const timer = setTimeout(() => {
      setIsLoading(false);
    }, 400);

    return () => clearTimeout(timer);
  }, [src, fallbackDuration]);

  useEffect(() => {
    if (!isLoading) return undefined;
    const safetyTimer = setTimeout(() => {
      setIsLoading(false);
    }, 400);
    return () => clearTimeout(safetyTimer);
  }, [isLoading, effectiveVideoSrc]);

  const handleLoadedMetadata = () => {
    setIsLoading(false);
    if (videoRef.current) {
      if (typeof playbackRate === 'number' && playbackRate > 0) {
        videoRef.current.playbackRate = playbackRate;
      }
      const vidDuration = videoRef.current.duration;
      if (vidDuration && !isNaN(vidDuration) && vidDuration !== Infinity) {
        setDuration(vidDuration);
      } else if (fallbackDuration > 0) {
        setDuration(fallbackDuration);
      }
      restorePositionIfPending(autoPlay);
      const pendingSeek = sessionStorage.getItem('pending_video_seek_seconds');
      if (pendingSeek !== null) {
        const sec = Number(pendingSeek);
        sessionStorage.removeItem('pending_video_seek_seconds');
        if (!Number.isNaN(sec) && sec >= 0) {
          videoRef.current.currentTime = sec;
          setCurrentTime(sec);
          if (typeof videoRef.current.pause === 'function') videoRef.current.pause();
          setIsPlaying(false);
        }
      }
    }
  };

  const handlePlaybackRateChange = useCallback((rate) => {
    const numRate = parseFloat(rate);
    if (!isNaN(numRate) && numRate > 0) {
      setPlaybackRate(numRate);
      if (videoRef.current) {
        videoRef.current.playbackRate = numRate;
      }
      try {
        localStorage.setItem('area_de_membros_playback_rate', String(numRate));
      } catch {
        // Ignora erros de localStorage
      }
      savePlaybackRateApi(numRate);
    }
  }, []);

  useEffect(() => {
    if (duration === 0 && fallbackDuration > 0) {
      setDuration(fallbackDuration);
    }
  }, [fallbackDuration, duration]);

  const updateBuffered = useCallback(() => {
    if (!videoRef.current) return;
    const b = videoRef.current.buffered;
    const curTime = videoRef.current.currentTime;
    const effectiveDur = duration > 0 ? duration : fallbackDuration;
    if (b && b.length > 0 && effectiveDur > 0) {
      let currentBufferedEnd = 0;
      for (let i = 0; i < b.length; i++) {
        if (b.start(i) <= curTime && curTime <= b.end(i)) {
          currentBufferedEnd = b.end(i);
          break;
        } else if (b.end(i) > currentBufferedEnd) {
          currentBufferedEnd = b.end(i);
        }
      }
      setBufferedPercentage(Math.min(100, Math.max(0, (currentBufferedEnd / effectiveDur) * 100)));
    }
  }, [duration, fallbackDuration]);

  const handleTimeUpdate = () => {
    if (!isScrubbing && videoRef.current) {
      const cur = videoRef.current.currentTime;
      setCurrentTime(cur);
      const vidDuration = videoRef.current.duration;
      if (vidDuration && !isNaN(vidDuration) && vidDuration !== Infinity && vidDuration !== duration) {
        setDuration(vidDuration);
      }
      if (isBuffering && videoRef.current.readyState >= 2) {
        setIsBuffering(false);
      }
      updateBuffered();
    }
  };

  const togglePlay = useCallback(() => {
    if (!videoRef.current) return;
    setIsLoading(false);
    if (videoRef.current.paused || videoRef.current.ended) {
      if (videoRef.current.readyState < 2) {
        setIsBuffering(true);
      }
      videoRef.current.play().then(() => {
        setIsPlaying(true);
        setIsBuffering(false);
      }).catch(() => {
        setIsBuffering(false);
        setIsPlaying(false);
      });
    } else {
      videoRef.current.pause();
      setIsPlaying(false);
      setIsBuffering(false);
    }
  }, []);

  const handleSkipBackward10 = () => {
    if (!videoRef.current) return;
    const newTime = Math.max(0, videoRef.current.currentTime - 10);
    videoRef.current.currentTime = newTime;
    setCurrentTime(newTime);
  };

  const handleSkipForward10 = () => {
    if (!videoRef.current) return;
    const maxTime = duration > 0 ? duration : (videoRef.current.duration || 99999);
    const newTime = Math.min(maxTime, videoRef.current.currentTime + 10);
    videoRef.current.currentTime = newTime;
    setCurrentTime(newTime);
  };

  const calculateProgressFromEvent = useCallback((e) => {
    if (!progressBarRef.current) return 0;
    const rect = progressBarRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const width = rect.width;
    return Math.max(0, Math.min(1, clickX / width));
  }, []);

  const seekToPercentage = useCallback((percentage) => {
    const effectiveDuration = duration > 0 ? duration : fallbackDuration;
    if (effectiveDuration > 0 && videoRef.current) {
      const targetTime = percentage * effectiveDuration;
      videoRef.current.currentTime = targetTime;
      setCurrentTime(targetTime);
    }
  }, [duration, fallbackDuration]);

  const handleProgressBarMouseDown = (e) => {
    setIsScrubbing(true);
    seekToPercentage(calculateProgressFromEvent(e));

    const handleMouseMove = (moveEvent) => {
      seekToPercentage(calculateProgressFromEvent(moveEvent));
    };

    const handleMouseUp = () => {
      setIsScrubbing(false);
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
  };

  const toggleMute = () => {
    if (!videoRef.current) return;
    const nextMuted = !isMuted;
    setIsMuted(nextMuted);
    videoRef.current.muted = nextMuted;
  };

  const handleVolumeChange = (eOrVal) => {
    const raw = typeof eOrVal === 'object' && eOrVal !== null ? eOrVal.target?.value : eOrVal;
    const newVol = parseFloat(raw);
    if (Number.isNaN(newVol)) return;
    setVolume(newVol);
    if (videoRef.current) {
      videoRef.current.volume = newVol;
      const muted = newVol === 0;
      setIsMuted(muted);
      videoRef.current.muted = muted;
    }
  };

  const lockLandscapeOrientation = () => {
    try {
      const orientationApi = typeof screen !== 'undefined' ? screen.orientation : null;
      if (orientationApi && typeof orientationApi.lock === 'function') {
        const res = orientationApi.lock('landscape');
        if (res && typeof res.catch === 'function') res.catch(() => {});
      }
    } catch {
      // Nem todos os navegadores/desktops suportam orientation.lock
    }
  };

  const unlockScreenOrientation = () => {
    try {
      const orientationApi = typeof screen !== 'undefined' ? screen.orientation : null;
      if (orientationApi && typeof orientationApi.unlock === 'function') {
        orientationApi.unlock();
      }
    } catch {
      // Silencioso em navegadores sem suporte
    }
  };

  const toggleFullscreen = () => {
    const container = containerRef.current;
    const videoEl = videoRef.current;
    const fsElement = document.fullscreenElement || document.webkitFullscreenElement;

    if (!fsElement) {
      const requestFs = container?.requestFullscreen || container?.webkitRequestFullscreen;
      if (typeof requestFs === 'function') {
        Promise.resolve(requestFs.call(container))
          .then(() => {
            setIsFullscreen(true);
            lockLandscapeOrientation();
          })
          .catch(() => {
            if (typeof videoEl?.webkitEnterFullscreen === 'function') {
              try {
                videoEl.webkitEnterFullscreen();
              } catch {
                // ignora falha no fallback iOS
              }
            }
          });
      } else if (typeof videoEl?.webkitEnterFullscreen === 'function') {
        try {
          videoEl.webkitEnterFullscreen();
        } catch {
          // ignora falha no fallback iOS
        }
      }
    } else {
      const exitFs = document.exitFullscreen || document.webkitExitFullscreen;
      if (typeof exitFs === 'function') {
        Promise.resolve(exitFs.call(document))
          .then(() => {
            setIsFullscreen(false);
            unlockScreenOrientation();
          })
          .catch(() => {});
      }
    }
  };

  useEffect(() => {
    const onFullscreenChange = () => {
      const active = Boolean(document.fullscreenElement || document.webkitFullscreenElement);
      setIsFullscreen(active);
      if (!active) unlockScreenOrientation();
    };
    document.addEventListener('fullscreenchange', onFullscreenChange);
    document.addEventListener('webkitfullscreenchange', onFullscreenChange);
    return () => {
      document.removeEventListener('fullscreenchange', onFullscreenChange);
      document.removeEventListener('webkitfullscreenchange', onFullscreenChange);
      unlockScreenOrientation();
    };
  }, []);

  const resetHideControlsTimer = useCallback(() => {
    setShowControls(true);
    if (hideControlsTimeoutRef.current) clearTimeout(hideControlsTimeoutRef.current);
    if (isPlaying) {
      hideControlsTimeoutRef.current = setTimeout(() => {
        if (!isScrubbing) setShowControls(false);
      }, 3000);
    }
  }, [isPlaying, isScrubbing]);

  const seekToSeconds = useCallback((targetSec, pause = false) => {
    const effectiveDur = duration > 0 ? duration : fallbackDuration;
    const boundedTime = Math.max(0, Math.min(effectiveDur || targetSec, targetSec));
    if (videoRef.current) {
      videoRef.current.currentTime = boundedTime;
      setCurrentTime(boundedTime);
      if (pause && typeof videoRef.current.pause === 'function') {
        videoRef.current.pause();
        setIsPlaying(false);
      }
    }
  }, [duration, fallbackDuration]);

  useEffect(() => {
    const handleGlobalSeek = (e) => {
      if (typeof e?.detail?.seconds === 'number') {
        seekToSeconds(e.detail.seconds, Boolean(e?.detail?.pause));
      }
    };
    window.addEventListener('video-seek-to', handleGlobalSeek);
    return () => window.removeEventListener('video-seek-to', handleGlobalSeek);
  }, [seekToSeconds]);

  usePlayerKeyboardShortcuts({
    togglePlay,
    handleSkipBackward10,
    handleSkipForward10,
    toggleFullscreen,
    toggleMute,
    volume,
    handleVolumeChange,
    toggleTheaterMode: onToggleTheaterMode,
    resetHideControlsTimer,
    isEnabled: true,
  });

  const effectiveDuration = duration > 0 ? duration : fallbackDuration;
  const progressPercentage = effectiveDuration > 0 ? (currentTime / effectiveDuration) * 100 : 0;
  const remainingSeconds = Math.max(0, effectiveDuration - currentTime);

  return {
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
  };
}
