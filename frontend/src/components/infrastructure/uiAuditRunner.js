/**
 * Motor de Auditoria de Interface em Segundo Plano (iframe oculto na mesma sessão).
 * Percorre todos os itens da barra lateral, testa botões seguros (sub-abas, filtros)
 * e captura erros de API (HTTP >= 400), exceções de JavaScript e erros de console.
 */

const DANGEROUS_PATTERNS = [
  'excluir', 'apagar', 'deletar', 'delete', 'remover', 'remove',
  'sair', 'logout', 'desconectar', 'desativar', 'ativar', 'bloquear', 'banir',
  'salvar', 'save', 'enviar', 'send', 'disparar', 'publicar', 'confirmar', 'confirm',
  'criar', 'novo', 'nova', 'adicionar', 'editar', 'edit', 'alterar', 'atualizar',
  'resetar', 'limpar', 'restaurar', 'backup', 'baixar', 'download', 'exportar', 'importar',
  'executar auditoria', 'run-course-audit', 'testar', 'sincronizar', 'reprocessar',
  'gerar', 'pagar', 'comprar', 'assinar', 'instalar', 'fechar', 'cancelar', 'voltar',
  'compartilhar', 'copiar', 'excluir registro', 'marcar todas', 'redefinir', 'duplicar',
];

const SAFE_PRIORITY_PATTERNS = [
  'aba', 'tab', 'todos', 'todas', 'ativos', 'inativos', 'pendentes', 'conclu',
  'filtro', 'geral', 'resumo', 'histórico', 'historico', 'infraestrutura',
  'logs', 'relatos', 'comentários', 'comentarios', 'suporte', 'ranking',
  'conquistas', 'membros', 'canais', 'mensagens', 'config', 'visão', 'visao',
];

export function isSafeButtonToClick(btn) {
  if (!btn || btn.disabled) return false;
  if (btn.getAttribute('aria-disabled') === 'true') return false;
  if (btn.getAttribute('data-audit-ignore') === 'true') return false;

  const typeAttr = (btn.getAttribute('type') || '').toLowerCase();
  if (typeAttr === 'submit' || typeAttr === 'reset') return false;

  const text = (btn.textContent || '').trim().toLowerCase();
  const ariaLabel = (btn.getAttribute('aria-label') || '').trim().toLowerCase();
  const title = (btn.getAttribute('title') || '').trim().toLowerCase();
  const testId = (btn.getAttribute('data-testid') || '').trim().toLowerCase();
  const combined = `${text} ${ariaLabel} ${title} ${testId}`;

  // Ignora botões sem identificação legível (geralmente ícones de ação isolados)
  if (!text && !ariaLabel && !title) return false;
  if (text.length > 60) return false;

  for (const term of DANGEROUS_PATTERNS) {
    if (combined.includes(term)) return false;
  }

  return true;
}

function getButtonPriority(btn) {
  if (btn.getAttribute('role') === 'tab' || btn.hasAttribute('aria-selected')) return 0;
  const text = (btn.textContent || '').trim().toLowerCase();
  for (const term of SAFE_PRIORITY_PATTERNS) {
    if (text.includes(term)) return 1;
  }
  return 2;
}

function isElementVisible(el, win) {
  if (!el || !win) return false;
  try {
    const style = win.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
      return false;
    }
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  } catch {
    return false;
  }
}

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitForSelector(doc, selector, timeoutMs = 12000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    const el = doc.querySelector(selector);
    if (el) return el;
    await wait(150);
  }
  return null;
}

async function waitForIdleNetwork(getInFlightCount, minWaitMs = 550, maxWaitMs = 2400) {
  const start = Date.now();
  await wait(minWaitMs);
  while (Date.now() - start < maxWaitMs) {
    if (getInFlightCount() <= 0) {
      await wait(120);
      if (getInFlightCount() <= 0) break;
    }
    await wait(100);
  }
}

export async function runBackgroundUiAudit({
  onProgress,
  maxButtonsPerSection = 8,
} = {}) {
  const auditStart = performance.now();

  if (typeof document === 'undefined' || typeof window === 'undefined') {
    return {
      total_sections: 0,
      passed_sections: 0,
      failed_sections: 0,
      total_buttons_tested: 0,
      duration_ms: 0,
      sections: [],
    };
  }

  const iframe = document.createElement('iframe');
  iframe.setAttribute('data-testid', 'ui-audit-hidden-iframe');
  iframe.setAttribute('aria-hidden', 'true');
  iframe.tabIndex = -1;
  iframe.style.position = 'fixed';
  iframe.style.left = '-9999px';
  iframe.style.top = '0';
  iframe.style.width = '1366px';
  iframe.style.height = '900px';
  iframe.style.opacity = '0';
  iframe.style.pointerEvents = 'none';
  iframe.style.border = 'none';

  const sectionsReport = [];
  let totalButtonsTested = 0;

  try {
    const loadPromise = new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('Tempo esgotado ao carregar aplicação em segundo plano.')), 15000);
      iframe.onload = () => {
        clearTimeout(timer);
        resolve();
      };
      iframe.onerror = () => {
        clearTimeout(timer);
        reject(new Error('Falha ao carregar o ambiente isolado de auditoria.'));
      };
    });

    iframe.src = `${window.location.origin}/?__ui_audit=1`;
    document.body.appendChild(iframe);
    await loadPromise;

    const win = iframe.contentWindow;
    const doc = iframe.contentDocument || win?.document;
    if (!win || !doc) {
      throw new Error('Não foi possível acessar o documento do ambiente de auditoria.');
    }

    let inFlight = 0;
    let currentApiErrors = [];
    let currentJsErrors = [];

    const pushUnique = (list, msg) => {
      const clean = String(msg || '').trim().slice(0, 300);
      if (clean && !list.includes(clean) && list.length < 30) {
        list.push(clean);
      }
    };

    // Intercepta fetch dentro do iframe
    const originalFetch = win.fetch?.bind(win);
    if (originalFetch) {
      win.fetch = async (...args) => {
        inFlight += 1;
        const rawUrl = typeof args[0] === 'string' ? args[0] : (args[0]?.url || '');
        const method = (args[1]?.method || (typeof args[0] === 'object' ? args[0]?.method : 'GET') || 'GET').toUpperCase();
        try {
          const response = await originalFetch(...args);
          if (response && response.status >= 400) {
            pushUnique(currentApiErrors, `${method} ${rawUrl} → HTTP ${response.status}`);
          }
          return response;
        } catch (err) {
          if (err?.name !== 'AbortError') {
            pushUnique(currentApiErrors, `${method} ${rawUrl} → Erro de rede: ${err?.message || 'falha'}`);
          }
          throw err;
        } finally {
          inFlight = Math.max(0, inFlight - 1);
        }
      };
    }

    // Intercepta erros de console e exceções JS
    const originalConsoleError = win.console?.error?.bind(win.console);
    if (win.console && originalConsoleError) {
      win.console.error = (...args) => {
        const msg = args
          .map((a) => (a instanceof Error ? a.message : typeof a === 'string' ? a : ''))
          .filter(Boolean)
          .join(' ');
        if (msg && !msg.includes('ResizeObserver') && !msg.includes('AbortError')) {
          pushUnique(currentJsErrors, msg);
        }
        originalConsoleError(...args);
      };
    }

    win.addEventListener('error', (event) => {
      const msg = event?.message || event?.error?.message || 'Erro de execução JavaScript';
      if (!String(msg).includes('ResizeObserver')) {
        pushUnique(currentJsErrors, msg);
      }
    });

    win.addEventListener('unhandledrejection', (event) => {
      const reason = event?.reason;
      const msg = reason instanceof Error ? reason.message : String(reason || 'Promise rejeitada sem tratamento');
      if (!msg.includes('AbortError')) {
        pushUnique(currentJsErrors, msg);
      }
    });

    // Aguarda a barra lateral ficar pronta
    const firstNav = await waitForSelector(doc, '[data-testid^="nav-item-"]', 12000);
    if (!firstNav) {
      throw new Error('Barra lateral não carregou dentro do tempo esperado.');
    }

    // Expande categorias recolhidas para testar 100% dos menus
    const collapsedToggles = Array.from(
      doc.querySelectorAll('[data-testid^="nav-category-toggle-"][aria-expanded="false"]')
    );
    for (const toggle of collapsedToggles) {
      toggle.click();
      await wait(80);
    }

    const navButtons = Array.from(doc.querySelectorAll('[data-testid^="nav-item-"]'));
    const navItems = navButtons.map((btn) => {
      const testId = btn.getAttribute('data-testid') || '';
      const id = testId.replace('nav-item-', '') || 'unknown';
      const label = (btn.textContent || id).replace(/\d+$/, '').trim() || id;
      return { id, label, testId };
    });

    const totalSections = navItems.length;
    onProgress?.({
      stage: 'ui',
      message: `Iniciando varredura de ${totalSections} seções da barra lateral...`,
      completed: 0,
      total: totalSections,
      sections: [],
    });

    for (let idx = 0; idx < navItems.length; idx += 1) {
      const item = navItems[idx];
      const sectionStart = performance.now();
      currentApiErrors = [];
      currentJsErrors = [];
      const testedButtons = [];

      onProgress?.({
        stage: 'ui',
        message: `Testando "${item.label}" (${idx + 1}/${totalSections})...`,
        completed: idx,
        total: totalSections,
        currentLabel: item.label,
        sections: [...sectionsReport],
      });

      const navBtn = doc.querySelector(`[data-testid="${item.testId}"]`);
      if (!navBtn) {
        currentJsErrors.push(`Botão de menu "${item.label}" não encontrado no DOM.`);
      } else {
        navBtn.click();
        await waitForIdleNetwork(() => inFlight, 550, 2200);

        // Verifica se a tela renderizou conteúdo visível
        const mainArea = doc.querySelector('main') || doc.querySelector('.main-content') || doc.body;
        const mainText = (mainArea?.innerText || '').trim();
        if (!mainText || mainText.length < 5) {
          currentJsErrors.push('Tela renderizou vazia (possível quebra de componente).');
        }

        // Busca botões seguros dentro da área principal (fora da sidebar)
        const sidebarEl = doc.querySelector('aside.sidebar');
        const allButtons = Array.from(mainArea ? mainArea.querySelectorAll('button') : []).filter((btn) => {
          if (sidebarEl && sidebarEl.contains(btn)) return false;
          if (!isElementVisible(btn, win)) return false;
          return isSafeButtonToClick(btn);
        });

        // Ordena priorizando sub-abas e filtros, e deduplica por texto
        allButtons.sort((a, b) => getButtonPriority(a) - getButtonPriority(b));
        const seenLabels = new Set();
        const candidateButtons = [];
        for (const btn of allButtons) {
          const btnLabel = (btn.textContent || btn.getAttribute('aria-label') || btn.getAttribute('title') || '').trim();
          const key = btnLabel.toLowerCase();
          if (!key || seenLabels.has(key)) continue;
          seenLabels.add(key);
          candidateButtons.push({ btn, label: btnLabel.slice(0, 60) });
          if (candidateButtons.length >= maxButtonsPerSection) break;
        }

        for (const { btn, label } of candidateButtons) {
          if (!doc.contains(btn)) continue;
          try {
            btn.click();
            testedButtons.push(label);
            totalButtonsTested += 1;
            await waitForIdleNetwork(() => inFlight, 220, 1000);
            // Fecha eventuais popups/modais abertos com Escape
            win.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
          } catch (clickErr) {
            currentJsErrors.push(`Erro ao clicar em "${label}": ${clickErr?.message || 'falha'}`);
          }
        }
      }

      const sectionDuration = Math.round(performance.now() - sectionStart);
      const hasErrors = currentApiErrors.length > 0 || currentJsErrors.length > 0;
      const sectionResult = {
        id: item.id,
        label: item.label,
        status: hasErrors ? 'error' : 'ok',
        duration_ms: sectionDuration,
        buttons_tested: testedButtons.length,
        tested_buttons: testedButtons,
        api_errors: [...currentApiErrors],
        js_errors: [...currentJsErrors],
      };
      sectionsReport.push(sectionResult);

      onProgress?.({
        stage: 'ui',
        message: `Verificado "${item.label}" (${idx + 1}/${totalSections})`,
        completed: idx + 1,
        total: totalSections,
        currentLabel: item.label,
        sections: [...sectionsReport],
      });
    }
  } finally {
    if (iframe.parentNode) {
      iframe.parentNode.removeChild(iframe);
    }
  }

  const passedSections = sectionsReport.filter((s) => s.status === 'ok').length;
  const failedSections = sectionsReport.length - passedSections;
  const totalDurationMs = Math.round(performance.now() - auditStart);

  return {
    total_sections: sectionsReport.length,
    passed_sections: passedSections,
    failed_sections: failedSections,
    total_buttons_tested: totalButtonsTested,
    duration_ms: totalDurationMs,
    sections: sectionsReport,
  };
}
