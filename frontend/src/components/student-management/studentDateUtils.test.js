import { describe, it, expect } from 'vitest';
import {
  parseUtcDate,
  formatBrasiliaDateTime,
  formatBrasiliaDate,
  formatBrasiliaTime,
  getBrasiliaDateString,
  formatHoursAndMinutes,
  formatCourseRemainingTime,
  formatModuleDisplayLabel,
} from './studentDateUtils';

describe('studentDateUtils', () => {
  it('converte timestamp UTC sem indicador Z para horário de Brasília (UTC-3)', () => {
    // 13:48 UTC corresponde exatamente a 10:48 no horário de Brasília (America/Sao_Paulo)
    const rawUtcString = '2026-10-01T13:48:00';
    const formatted = formatBrasiliaDateTime(rawUtcString);
    expect(formatted).toBe('01/10/2026 às 10:48');
  });

  it('converte timestamp UTC com Z para horário de Brasília (UTC-3)', () => {
    const rawUtcString = '2026-10-01T13:48:00Z';
    const formatted = formatBrasiliaDateTime(rawUtcString);
    expect(formatted).toBe('01/10/2026 às 10:48');
  });

  it('formata apenas a data no horário de Brasília', () => {
    const rawUtcString = '2026-10-01T02:30:00Z'; // Em Brasília (UTC-3) é 30/09/2026 às 23:30
    const formatted = formatBrasiliaDate(rawUtcString);
    expect(formatted).toBe('30/09/2026');
  });

  it('formata apenas a hora no horário de Brasília', () => {
    const rawUtcString = '2026-10-01T13:48:00Z';
    const formatted = formatBrasiliaTime(rawUtcString);
    expect(formatted).toBe('10:48');
  });

  it('retorna traço para datas nulas ou inválidas', () => {
    expect(formatBrasiliaDateTime(null)).toBe('—');
    expect(formatBrasiliaDateTime('')).toBe('—');
    expect(formatBrasiliaDateTime('data_invalida')).toBe('—');
    expect(formatBrasiliaDate(null)).toBe('—');
    expect(formatBrasiliaTime(null)).toBe('—');
  });

  it('extrai corretamente a string de data YYYY-MM-DD no fuso de Brasília', () => {
    expect(getBrasiliaDateString('2026-11-04T04:36:00Z')).toBe('2026-11-04');
    expect(getBrasiliaDateString('2026-11-03T23:38:00Z')).toBe('2026-11-03');
  });

  it('formata adequadamente horas e minutos combinados', () => {
    expect(formatHoursAndMinutes(3, 59)).toBe('3h 59min');
    expect(formatHoursAndMinutes(2, 0)).toBe('2h');
    expect(formatHoursAndMinutes(0, 45)).toBe('45 min');
    expect(formatHoursAndMinutes(0, 0)).toBe('menos de 1 min');
  });

  it('exibe horas e minutos restantes no mesmo dia (cenário da captura)', () => {
    // Momento atual em Brasília: 04/11/2026 às 08:22 (11:22 UTC)
    const nowSimulated = '2026-11-04T11:22:00Z';
    // Expiração: 04/11/2026 às 12:21 (15:21 UTC) -> faltam 3h 59min
    const expiresAt = '2026-11-04T15:21:00Z';

    const info = formatCourseRemainingTime(expiresAt, false, nowSimulated);
    expect(info).not.toBeNull();
    expect(info.isExpired).toBe(false);
    expect(info.daysLeft).toBe(0);
    expect(info.hoursLeft).toBe(3);
    expect(info.minutesLeft).toBe(59);
    expect(info.text).toBe('Expira hoje! (3h 59min restantes)');
  });

  it('NÃO diz que expira hoje quando o término for no dia seguinte (04/11) no fuso de Brasília', () => {
    const nowSimulated = '2026-11-03T23:38:00Z';
    const expiresAt = '2026-11-04T04:36:00Z';

    const info = formatCourseRemainingTime(expiresAt, false, nowSimulated);
    expect(info).not.toBeNull();
    expect(info.isExpired).toBe(false);
    expect(info.daysLeft).toBe(1);
    expect(info.text).toContain('Expira amanhã!');
    expect(info.text).toContain('4h 58min restantes');
    expect(info.text).not.toContain('Expira hoje');
  });

  it('indica acesso expirado quando a data já passou', () => {
    const nowSimulated = '2026-11-03T17:00:00Z';
    const expiresAt = '2026-11-03T12:00:00Z';

    const info = formatCourseRemainingTime(expiresAt, false, nowSimulated);
    expect(info.isExpired).toBe(true);
    expect(info.text).toBe('Acesso Expirado');
  });

  describe('formatModuleDisplayLabel', () => {
    it('formata módulo sem prefixo numérico incluindo o número ordinal e nome do módulo', () => {
      expect(formatModuleDisplayLabel('Introdução a Astrologia', 1)).toBe('Módulo 01 - Introdução a Astrologia');
      expect(formatModuleDisplayLabel('Os Personagens Da Aventura', 2)).toBe('Módulo 02 - Os Personagens Da Aventura');
      expect(formatModuleDisplayLabel('Prática Avançada', 10)).toBe('Módulo 10 - Prática Avançada');
    });

    it('preserva módulos que já contenham o prefixo de numeração no próprio título', () => {
      expect(formatModuleDisplayLabel('Módulo 01 - Trânsitos', 1)).toBe('Módulo 01 - Trânsitos');
      expect(formatModuleDisplayLabel('Módulo 1 - Fundamentos', 1)).toBe('Módulo 1 - Fundamentos');
      expect(formatModuleDisplayLabel('Modulo 2: Avançado', 2)).toBe('Modulo 2: Avançado');
    });

    it('remove prefixo solto "Módulo:" sem número e adiciona o número ordinal correto', () => {
      expect(formatModuleDisplayLabel('Módulo: Introdução', 1)).toBe('Módulo 01 - Introdução');
      expect(formatModuleDisplayLabel('Módulo - Aprofundamento', 3)).toBe('Módulo 03 - Aprofundamento');
    });

    it('faz fallback adequado quando não há numeração ordinal informada', () => {
      expect(formatModuleDisplayLabel('Módulo Geral', null)).toBe('Módulo Geral');
      expect(formatModuleDisplayLabel('Geral', null)).toBe('Módulo: Geral');
      expect(formatModuleDisplayLabel(null, null)).toBeNull();
      expect(formatModuleDisplayLabel('', 1)).toBeNull();
    });
  });

  describe('getNearestCourseRenewal', () => {
    it('retorna vitalício, dias restantes ou expirado priorizando o curso mais próximo', async () => {
      const { getNearestCourseRenewal } = await import('./studentDateUtils');
      const now = '2026-12-18T15:00:00Z';

      expect(getNearestCourseRenewal([], now)).toBeNull();
      expect(getNearestCourseRenewal([{ course_title: 'Curso A', expires_at: null }], now).text).toBe('Vitalício');

      const nearest = getNearestCourseRenewal([
        { course_title: 'Curso Longo', expires_at: '2027-02-18T15:00:00Z' },
        { course_title: 'Curso Curto', expires_at: '2026-12-30T15:00:00Z' },
      ], now);
      expect(nearest.text).toBe('Renova em 12 dias');
      expect(nearest.courseTitle).toBe('Curso Curto');

      const exp = getNearestCourseRenewal([
        { course_title: 'Curso Vencido', expires_at: '2026-12-10T15:00:00Z' },
      ], now);
      expect(exp.text).toBe('Acesso Expirado');
      expect(exp.severity).toBe('expired');
    });
  });
});
