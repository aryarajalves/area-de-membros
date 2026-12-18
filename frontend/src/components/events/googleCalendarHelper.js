/**
 * Helper para geração de links universais de adição à agenda (Google Agenda e iCal).
 */

export function parseUtcDate(dateString) {
  if (!dateString) return null;
  if (dateString instanceof Date) {
    return isNaN(dateString.getTime()) ? null : dateString;
  }
  const raw = String(dateString).trim();
  if (!raw) return null;
  const hasTz = /(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(raw);
  const normalized = !hasTz && /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(raw)
    ? `${raw.replace(' ', 'T')}Z`
    : raw;
  const parsed = new Date(normalized);
  return isNaN(parsed.getTime()) ? null : parsed;
}

export function toBrasiliaInputValue(dateString) {
  const date = parseUtcDate(dateString);
  if (!date) return '';
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Sao_Paulo',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date);
  const map = Object.fromEntries(parts.map((p) => [p.type, p.value]));
  const hour = map.hour === '24' ? '00' : map.hour;
  return `${map.year}-${map.month}-${map.day}T${hour}:${map.minute}`;
}

export function brasiliaInputToUtcIso(inputValue) {
  if (!inputValue) return '';
  const raw = String(inputValue).trim();
  if (!raw) return '';
  if (/(?:[zZ]|[+-]\d{2}:?\d{2})$/.test(raw)) {
    const d = new Date(raw);
    return isNaN(d.getTime()) ? '' : d.toISOString();
  }
  const withSeconds = raw.length === 16 ? `${raw}:00` : raw;
  const d = new Date(`${withSeconds}-03:00`);
  return isNaN(d.getTime()) ? '' : d.toISOString();
}

export function generateGoogleCalendarUrl({ title, description = '', startTime, endTime, meetingUrl = '' }) {
  if (!startTime) return '';

  const start = parseUtcDate(startTime);
  if (!start) return '';

  const parsedEnd = parseUtcDate(endTime);
  const end = parsedEnd || new Date(start.getTime() + 60 * 60 * 1000); // 1 hora padrão de duração

  const formatUtc = (d) => d.toISOString().replace(/-|:|\.\d+/g, '');
  const dates = `${formatUtc(start)}/${formatUtc(end)}`;

  let detailsText = description || '';
  if (meetingUrl) {
    detailsText = detailsText
      ? `${detailsText}\n\n🔗 Link da Transmissão: ${meetingUrl}`
      : `🔗 Link da Transmissão: ${meetingUrl}`;
  }

  const params = new URLSearchParams({
    action: 'TEMPLATE',
    text: title,
    dates,
    details: detailsText,
    location: meetingUrl || 'Transmissão Ao Vivo (Online)',
  });

  return `https://calendar.google.com/calendar/render?${params.toString()}`;
}

export function formatBrasiliaDate(dateString) {
  if (!dateString) return '';
  const date = parseUtcDate(dateString);
  if (!date) return '';

  // Formata explicitamente em Horário de Brasília (America/Sao_Paulo)
  return new Intl.DateTimeFormat('pt-BR', {
    timeZone: 'America/Sao_Paulo',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function getEventStatus(startTime, endTime) {
  const now = new Date();
  const start = parseUtcDate(startTime);
  if (!start) return 'past';
  const parsedEnd = parseUtcDate(endTime);
  const end = parsedEnd || new Date(start.getTime() + 2 * 60 * 60 * 1000);

  if (now >= start && now <= end) {
    return 'live'; // Ao Vivo Agora
  }
  if (now < start) {
    return 'upcoming'; // Próximo
  }
  return 'past'; // Encerrado
}
