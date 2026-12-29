/**
 * Utilitários para formatação e normalização de dados de aulas e controle de tempo de vídeos.
 */

/**
 * Converte segundos para o formato cronômetro exato MM:SS ou HH:MM:SS (ex: 15:30, 25:40, 01:10:20).
 *
 * @param {number} seconds
 * @returns {string}
 */
export function formatSecondsToClock(seconds = 0) {
  if (!seconds || seconds <= 0 || isNaN(seconds)) return '00:00';
  const totalSec = Math.round(seconds);
  const hours = Math.floor(totalSec / 3600);
  const minutes = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  if (hours > 0) {
    return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }
  return `${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

/**
 * Lê os metadados de duração em segundos de um arquivo de vídeo local no navegador.
 *
 * @param {File} file
 * @returns {Promise<number>}
 */
export function getVideoFileDuration(file) {
  return new Promise((resolve) => {
    if (!file) return resolve(0);
    try {
      const video = document.createElement('video');
      video.preload = 'metadata';
      const url = URL.createObjectURL(file);
      let settled = false;

      const finish = (val) => {
        if (!settled) {
          settled = true;
          try { URL.revokeObjectURL(url); } catch {}
          resolve(val || 0);
        }
      };

      video.onloadedmetadata = () => finish(video.duration || 0);
      video.onerror = () => finish(0);
      video.src = url;

      // Timeout generoso (5s) em navegador real para vídeos grandes; 50ms em jsdom/testes
      const isTestEnv = typeof import.meta !== 'undefined' && import.meta.env?.MODE === 'test';
      setTimeout(() => finish(0), isTestEnv ? 50 : 5000);
    } catch {
      resolve(0);
    }
  });
}

/**
 * Normaliza e formata a duração da aula para exibição na interface.
 * Se o valor for apenas numérico (ex: "20"), retorna "20 min".
 * Se já contiver unidade ou formato de relógio (ex: "20 min" ou "15:30"), mantém o valor.
 *
 * @param {string|number|null} duration
 * @returns {string}
 */
export function formatLessonDuration(duration) {
  if (duration === null || duration === undefined) return '';
  const trimmed = String(duration).trim();
  if (!trimmed) return '';

  if (/^\d+$/.test(trimmed)) {
    return `${trimmed} min`;
  }

  return trimmed;
}

/**
 * Normaliza a duração para persistência antes de enviar à API.
 * Se o usuário preencher apenas "20", converte para "20 min".
 *
 * @param {string|number|null} duration
 * @returns {string|null}
 */
export function normalizeLessonDuration(duration) {
  if (duration === null || duration === undefined) return null;
  const trimmed = String(duration).trim();
  if (!trimmed) return null;

  if (/^\d+$/.test(trimmed)) {
    return `${trimmed} min`;
  }

  return trimmed;
}

/**
 * Converte uma string de duração (ex: "20 min", "20", "15:30", "01:20:00") para segundos totais.
 * Útil para calcular porcentagem de progresso e tempo restante mesmo quando o vídeo está em streaming.
 *
 * @param {string|number|null} durationStr
 * @returns {number} Segundos totais (ou 0 se inválido)
 */
export function parseDurationToSeconds(durationStr) {
  if (durationStr === null || durationStr === undefined) return 0;
  if (typeof durationStr === 'number') return Math.max(0, durationStr);

  const trimmed = String(durationStr).trim().toLowerCase();
  if (!trimmed) return 0;

  // Formato relógio "HH:MM:SS" ou "MM:SS"
  if (trimmed.includes(':')) {
    const parts = trimmed.split(':').map((p) => parseInt(p, 10) || 0);
    if (parts.length === 3) {
      return parts[0] * 3600 + parts[1] * 60 + parts[2];
    }
    if (parts.length === 2) {
      return parts[0] * 60 + parts[1];
    }
  }

  // Formato "20 min", "20min", "20 m"
  const minMatch = trimmed.match(/^(\d+(?:\.\d+)?)\s*(?:min|m|minutos)?$/);
  if (minMatch) {
    return Math.round(parseFloat(minMatch[1]) * 60);
  }

  // Formato "1h 20min"
  const hourMinMatch = trimmed.match(/^(?:(\d+)\s*h(?:oras?)?)?\s*(?:(\d+)\s*m(?:in(?:utos?)?)?)?$/);
  if (hourMinMatch && (hourMinMatch[1] || hourMinMatch[2])) {
    const hours = parseInt(hourMinMatch[1], 10) || 0;
    const mins = parseInt(hourMinMatch[2], 10) || 0;
    return hours * 3600 + mins * 60;
  }

  const parsed = parseFloat(trimmed);
  return isNaN(parsed) ? 0 : Math.round(parsed * 60);
}

/**
 * Formata um total de segundos em formato de timer (MM:SS ou HH:MM:SS).
 *
 * @param {number} totalSeconds
 * @returns {string}
 */
export function formatSecondsToTimer(totalSeconds) {
  if (!totalSeconds || isNaN(totalSeconds) || totalSeconds < 0) return '00:00';

  const secs = Math.floor(totalSeconds);
  const hours = Math.floor(secs / 3600);
  const minutes = Math.floor((secs % 3600) / 60);
  const remainingSeconds = secs % 60;

  const pad = (n) => String(n).padStart(2, '0');

  if (hours > 0) {
    return `${pad(hours)}:${pad(minutes)}:${pad(remainingSeconds)}`;
  }
  return `${pad(minutes)}:${pad(remainingSeconds)}`;
}

/**
 * Verifica de forma híbrida se uma aula deve ser tratada como "Em Breve":
 * 1. Se foi explicitamente marcada com availability_status === 'coming_soon'
 * 2. Ou se a aula ainda não possui nenhum vídeo enviado/vinculado
 *
 * @param {object|null} lesson
 * @returns {boolean}
 */
export function isLessonComingSoon(lesson) {
  if (!lesson) return false;
  if (lesson.availability_status === 'coming_soon') return true;
  
  // Aulas de texto ou quiz não dependem de vídeo para estarem disponíveis
  if (lesson.content_type === 'text' || lesson.content_type === 'quiz') {
    return false;
  }

  const hasVideosArray = Array.isArray(lesson.videos) && lesson.videos.some((v) => v?.video_url && String(v.video_url).trim());
  const hasMainVideoUrl = Boolean(lesson.video_url && String(lesson.video_url).trim());
  return !hasVideosArray && !hasMainVideoUrl;
}

/**
 * Rola a tela suavemente até o container do módulo ou aula selecionada.
 * Especialmente benéfico no mobile onde a seção fica abaixo do banner/carrossel.
 *
 * @param {string} [elementId='selected-module-classroom-section']
 * @param {number} [delay=80]
 */
export function scrollToClassroomSection(elementId = 'selected-module-classroom-section', delay = 80) {
  if (typeof window === 'undefined') return;

  const performScroll = () => {
    const el = document.getElementById(elementId)
      || document.querySelector(`[data-testid="${elementId}"]`)
      || document.querySelector('[data-testid="selected-module-section"]');

    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  if (delay > 0) {
    setTimeout(performScroll, delay);
  } else {
    performScroll();
  }
}

/**
 * Formata um total de segundos em uma string amigável de horas e minutos (ex: "1h 15min", "45 min", "2h").
 *
 * @param {number} totalSeconds
 * @returns {string}
 */
export function formatHumanDuration(totalSeconds) {
  if (!totalSeconds || isNaN(totalSeconds) || totalSeconds <= 0) return '';
  if (totalSeconds < 60) {
    return `${Math.round(totalSeconds)}s`;
  }
  const totalMinutes = Math.round(totalSeconds / 60);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;

  if (hours > 0) {
    if (minutes === 0) {
      return `${hours}h`;
    }
    return `${hours}h ${String(minutes).padStart(2, '0')}min`;
  }
  return `${minutes} min`;
}

/**
 * Calcula a duração total em segundos de uma aula.
 * Quando a aula possui múltiplas partes (videos) no idioma principal com duração preenchida,
 * soma automaticamente todas as partes; caso contrário usa lesson.duration.
 *
 * @param {object|null} lesson
 * @returns {number}
 */
export function getLessonTotalDurationSeconds(lesson) {
  if (!lesson) return 0;
  const vids = Array.isArray(lesson.videos) ? lesson.videos : [];
  if (vids.length > 1) {
    const primaryLang = vids[0]?.language || 'pt';
    const langVids = vids.filter((v) => (v?.language || 'pt') === primaryLang);
    if (langVids.length > 1) {
      const partsSum = langVids.reduce((acc, v) => acc + parseDurationToSeconds(v?.duration), 0);
      if (partsSum > 0) {
        return partsSum;
      }
    }
  }
  return parseDurationToSeconds(lesson.duration);
}

/**
 * Retorna a duração formatada para exibição no card da aula.
 * Em aulas multi-partes, exibe a soma de todas as partes do idioma principal (ex: "01:15:00").
 *
 * @param {object|null} lesson
 * @returns {string}
 */
export function getLessonDisplayDuration(lesson) {
  if (!lesson) return '';
  const vids = Array.isArray(lesson.videos) ? lesson.videos : [];
  if (vids.length > 1) {
    const primaryLang = vids[0]?.language || 'pt';
    const langVids = vids.filter((v) => (v?.language || 'pt') === primaryLang);
    if (langVids.length > 1) {
      const partsSum = langVids.reduce((acc, v) => acc + parseDurationToSeconds(v?.duration), 0);
      if (partsSum > 0) {
        return formatSecondsToClock(partsSum);
      }
    }
  }
  return formatLessonDuration(lesson.duration);
}

/**
 * Calcula o total de aulas, total de segundos e a duração formatada para um módulo específico.
 *
 * @param {object|null} module
 * @returns {{ totalLessons: number, totalSeconds: number, formattedDuration: string }}
 */
export function calculateModuleStats(module) {
  const lessons = module?.lessons || [];
  let totalSeconds = 0;
  for (const l of lessons) {
    totalSeconds += getLessonTotalDurationSeconds(l);
  }
  return {
    totalLessons: lessons.length,
    totalSeconds,
    formattedDuration: formatHumanDuration(totalSeconds)
  };
}

/**
 * Calcula o total de aulas, total de segundos e a duração formatada para todo o curso (somando todos os módulos).
 *
 * @param {Array} modules
 * @returns {{ totalLessons: number, totalSeconds: number, formattedDuration: string }}
 */
export function calculateCourseStats(modules = []) {
  if (!Array.isArray(modules)) {
    return { totalLessons: 0, totalSeconds: 0, formattedDuration: '' };
  }
  let totalLessons = 0;
  let totalSeconds = 0;
  for (const m of modules) {
    const lessons = m?.lessons || [];
    totalLessons += lessons.length;
    for (const l of lessons) {
      totalSeconds += getLessonTotalDurationSeconds(l);
    }
  }
  return {
    totalLessons,
    totalSeconds,
    formattedDuration: formatHumanDuration(totalSeconds)
  };
}
