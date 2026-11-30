/**
 * Utilitários de segurança para escape de HTML e validação de URLs/embeds no Frontend.
 */

const SAFE_EMBED_HOSTS = new Set([
  'www.youtube.com',
  'youtube.com',
  'www.youtube-nocookie.com',
  'player.vimeo.com',
  'www.loom.com',
  'loom.com',
]);

/**
 * Escapa caracteres HTML especiais para prevenir DOM XSS em templates HTML.
 */
export function escapeHtml(str = '') {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Valida que uma URL externa usa estritamente protocolo http: ou https:.
 * Retorna a URL normalizada ou null se for insegura (ex: javascript:, data:, vbscript:).
 */
export function getSafeHttpUrl(url) {
  if (!url || typeof url !== 'string') return null;
  const trimmed = url.trim();
  if (!trimmed) return null;

  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return trimmed;
    }
    return null;
  } catch {
    return null;
  }
}

/**
 * Valida que uma URL de iframe embed usa https: e pertence a um provedor confiável
 * (YouTube, Vimeo ou Loom). Retorna a URL ou null se inválida.
 */
export function getSafeEmbedUrl(url) {
  const safeUrl = getSafeHttpUrl(url);
  if (!safeUrl) return null;

  try {
    const parsed = new URL(safeUrl);
    if (parsed.protocol !== 'https:') return null;
    if (!SAFE_EMBED_HOSTS.has(parsed.hostname.toLowerCase())) return null;
    return safeUrl;
  } catch {
    return null;
  }
}
