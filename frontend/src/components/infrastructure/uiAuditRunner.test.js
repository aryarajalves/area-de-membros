import { describe, it, expect } from 'vitest';
import { isSafeButtonToClick } from './uiAuditRunner';

function makeBtn({ text = '', type = 'button', disabled = false, ariaLabel = '', title = '', testId = '', auditIgnore = false } = {}) {
  const btn = document.createElement('button');
  btn.type = type;
  btn.textContent = text;
  btn.disabled = disabled;
  if (ariaLabel) btn.setAttribute('aria-label', ariaLabel);
  if (title) btn.setAttribute('title', title);
  if (testId) btn.setAttribute('data-testid', testId);
  if (auditIgnore) btn.setAttribute('data-audit-ignore', 'true');
  return btn;
}

describe('uiAuditRunner - isSafeButtonToClick', () => {
  it('permite sub-abas e filtros seguros', () => {
    expect(isSafeButtonToClick(makeBtn({ text: 'Infraestrutura & Recursos' }))).toBe(true);
    expect(isSafeButtonToClick(makeBtn({ text: 'Todos' }))).toBe(true);
    expect(isSafeButtonToClick(makeBtn({ text: 'Pendentes' }))).toBe(true);
    expect(isSafeButtonToClick(makeBtn({ text: 'Ranking Mensal' }))).toBe(true);
  });

  it('bloqueia botões destrutivos, de mutação, logout e submit', () => {
    expect(isSafeButtonToClick(makeBtn({ text: 'Excluir' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Apagar conta' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Salvar alterações' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Disparar Funil' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Executar Auditoria Agora' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ title: 'Sair', testId: 'logout-btn' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Confirmar', type: 'submit' }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Filtro', disabled: true }))).toBe(false);
    expect(isSafeButtonToClick(makeBtn({ text: 'Aba Segura', auditIgnore: true }))).toBe(false);
  });
});
