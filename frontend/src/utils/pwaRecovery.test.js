import { describe, it, expect, vi, beforeEach } from 'vitest';
import {
  isStaleAssetError,
  triggerSafeOneTimeReload,
  setupPwaRecoveryAndServiceWorker,
} from './pwaRecovery';

describe('pwaRecovery', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    sessionStorage.clear();
  });

  it('identifica erros de chunk/módulo antigo após deploy', () => {
    expect(isStaleAssetError(new Error('Failed to fetch dynamically imported module: /assets/index-old.js'))).toBe(true);
    expect(isStaleAssetError('Importing a module script failed.')).toBe(true);
    expect(isStaleAssetError('ChunkLoadError: Loading chunk 42 failed')).toBe(true);
    expect(isStaleAssetError(new Error('Erro comum de validação'))).toBe(false);
  });

  it('executa reload automático 1 vez e bloqueia loop dentro da janela de cooldown (30s)', () => {
    const reload = vi.fn();
    const fakeLocation = { reload };

    expect(triggerSafeOneTimeReload(sessionStorage, fakeLocation)).toBe(true);
    expect(reload).toHaveBeenCalledTimes(1);

    // Segunda chamada imediata dentro de 30s não pode causar loop infinito
    expect(triggerSafeOneTimeReload(sessionStorage, fakeLocation)).toBe(false);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('registra /sw.js com updateViaCache=none e chama registration.update()', async () => {
    const update = vi.fn().mockResolvedValue(undefined);
    const register = vi.fn().mockResolvedValue({ update });
    Object.defineProperty(navigator, 'serviceWorker', {
      value: { register },
      configurable: true,
    });

    setupPwaRecoveryAndServiceWorker();
    window.dispatchEvent(new Event('load'));
    await Promise.resolve();
    await Promise.resolve();

    expect(register).toHaveBeenCalledWith('/sw.js', { updateViaCache: 'none' });
    expect(update).toHaveBeenCalledTimes(1);
  });
});
