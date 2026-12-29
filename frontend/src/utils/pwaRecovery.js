/**
 * Utilitários de recuperação automática para PWA após deploys (evita tela branca
 * quando um ícone PWA antigo tenta carregar chunks/scripts com hash removido).
 */

const RELOAD_GUARD_KEY = 'pwa_chunk_reload_at';
const RELOAD_COOLDOWN_MS = 30000;

export function isStaleAssetError(reason) {
  const msg = String(reason?.message || reason || '').toLowerCase();
  return (
    msg.includes('failed to fetch dynamically imported module') ||
    msg.includes('importing a module script failed') ||
    msg.includes('loading chunk') ||
    msg.includes('chunkloaderror') ||
    msg.includes('error loading dynamically imported module')
  );
}

export function triggerSafeOneTimeReload(storage = window?.sessionStorage, locationObj = window?.location) {
  try {
    const now = Date.now();
    const last = Number(storage?.getItem?.(RELOAD_GUARD_KEY) || 0);
    if (last && now - last < RELOAD_COOLDOWN_MS) {
      return false;
    }
    storage?.setItem?.(RELOAD_GUARD_KEY, String(now));
    locationObj?.reload?.();
    return true;
  } catch {
    return false;
  }
}

export function setupPwaRecoveryAndServiceWorker() {
  if (typeof window === 'undefined') return;

  window.addEventListener('vite:preloadError', (event) => {
    event?.preventDefault?.();
    triggerSafeOneTimeReload();
  });

  window.addEventListener('unhandledrejection', (event) => {
    if (isStaleAssetError(event?.reason)) {
      triggerSafeOneTimeReload();
    }
  });

  if ('serviceWorker' in navigator && !window.Capacitor?.isNativePlatform?.()) {
    window.addEventListener('load', () => {
      navigator.serviceWorker
        .register('/sw.js', { updateViaCache: 'none' })
        .then((reg) => {
          reg?.update?.().catch?.(() => {});
        })
        .catch(() => {
          // Falha silenciosa em ambientes sem suporte a SW
        });
    });
  }
}
