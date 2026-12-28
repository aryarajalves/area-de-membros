/**
 * Registro em memória de vídeos que ainda estão sendo enviados para o Backblaze B2.
 * Usado para suprimir falsos positivos no Sentry quando o gestor abre a aula
 * antes de o upload em segundo plano terminar.
 */

const activeUploadKeys = new Set();

function extractVideoKey(rawUrl) {
  if (!rawUrl || typeof rawUrl !== 'string') return '';
  let decoded = rawUrl.trim();
  try {
    // Se vier encapsulado no video-proxy?video_url=..., extrai a URL interna
    if (decoded.includes('video_url=')) {
      const idx = decoded.indexOf('video_url=');
      const paramPart = decoded.slice(idx + 'video_url='.length).split('&')[0];
      decoded = decodeURIComponent(paramPart);
    }
  } catch {
    // mantém decoded original
  }
  const withoutQuery = decoded.split('?')[0].split('#')[0];
  const segments = withoutQuery.split('/').filter(Boolean);
  return segments.length > 0 ? segments[segments.length - 1].toLowerCase() : withoutQuery.toLowerCase();
}

export function markVideoUploadActive(videoUrl) {
  const key = extractVideoKey(videoUrl);
  if (key) activeUploadKeys.add(key);
}

export function unmarkVideoUploadActive(videoUrl) {
  const key = extractVideoKey(videoUrl);
  if (key) activeUploadKeys.delete(key);
}

export function isVideoUploadInProgress(videoUrl) {
  if (activeUploadKeys.size === 0) return false;
  const key = extractVideoKey(videoUrl);
  return Boolean(key && activeUploadKeys.has(key));
}

export function clearActiveVideoUploads() {
  activeUploadKeys.clear();
}
