import { useEffect, useState, useCallback } from 'react';

const VIDEO_EXTENSION_REGEX = /\.(mp4|webm|mov|m4v)(\?.*)?$/i;

// Cache global em sessão para evitar re-exibir spinner em imagens já baixadas entre Carrossel e Lightbox
const preloadedImageUrls = new Set();

export function clearCarouselPreloadCache() {
  preloadedImageUrls.clear();
}

export function isImageMediaUrl(url) {
  return Boolean(url) && !VIDEO_EXTENSION_REGEX.test(url);
}

/**
 * Pré-carrega em background os slides adjacentes ao slide atual ([i, i+1, i+2, i-1])
 * e informa se a imagem ativa ainda está baixando para exibir indicador suave de loading.
 */
export function useCarouselImagePreload(mediaUrls = [], currentIndex = 0, enabled = true) {
  const currentUrl = mediaUrls[currentIndex] || '';
  const [loadedTick, setLoadedTick] = useState(0);

  const preloadUrl = useCallback((url) => {
    if (!isImageMediaUrl(url) || preloadedImageUrls.has(url)) return;
    if (typeof window === 'undefined' || typeof window.Image !== 'function') return;

    const img = new window.Image();
    img.decoding = 'async';
    img.onload = () => {
      preloadedImageUrls.add(url);
      if (typeof img.decode === 'function') {
        img.decode().catch(() => {}).finally(() => setLoadedTick((t) => t + 1));
      } else {
        setLoadedTick((t) => t + 1);
      }
    };
    img.onerror = () => {
      // Evita ficar travado em loading caso a imagem falhe
      preloadedImageUrls.add(url);
      setLoadedTick((t) => t + 1);
    };
    img.src = url;
    if (img.complete && img.naturalWidth > 0) {
      preloadedImageUrls.add(url);
    }
  }, []);

  useEffect(() => {
    if (!enabled || !mediaUrls || mediaUrls.length === 0) return;
    const total = mediaUrls.length;
    const offsets = [0, 1, 2, -1];
    const indicesToPreload = new Set(
      offsets.map((offset) => ((currentIndex + offset) % total + total) % total)
    );
    indicesToPreload.forEach((idx) => {
      preloadUrl(mediaUrls[idx]);
    });
  }, [mediaUrls, currentIndex, enabled, preloadUrl]);

  const markUrlLoaded = useCallback((url) => {
    if (!url) return;
    preloadedImageUrls.add(url);
    setLoadedTick((t) => t + 1);
  }, []);

  const markUrlError = useCallback((url) => {
    if (!url) return;
    preloadedImageUrls.add(url);
    setLoadedTick((t) => t + 1);
  }, []);

  // `loadedTick` garante reavaliação quando o cache em memória é atualizado
  const isCurrentLoading =
    Boolean(enabled) &&
    isImageMediaUrl(currentUrl) &&
    loadedTick >= 0 &&
    !preloadedImageUrls.has(currentUrl);

  return {
    isCurrentLoading,
    markUrlLoaded,
    markUrlError,
  };
}
