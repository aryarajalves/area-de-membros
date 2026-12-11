import React, { useState } from 'react';
import { CheckCircle2, XCircle, LayoutGrid, Copy, Check } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

export function buildUiAuditCopyText(uiAudit) {
  if (!uiAudit || !Array.isArray(uiAudit.sections)) return '';
  const durationSec = Math.round((uiAudit.duration_ms || 0) / 100) / 10;
  const lines = [
    '=== AUDITORIA DE TELAS & BOTÕES DA BARRA LATERAL ===',
    `Resumo: ${uiAudit.passed_sections}/${uiAudit.total_sections} telas OK | ${uiAudit.total_buttons_tested} botões testados | Duração: ${durationSec}s`,
    '',
  ];

  const failedSections = uiAudit.sections.filter((sec) => sec.status !== 'ok');
  if (failedSections.length > 0) {
    lines.push(`ERROS ENCONTRADOS (${failedSections.length} tela(s)):`);
    for (const sec of failedSections) {
      const errs = [...(sec.api_errors || []), ...(sec.js_errors || [])];
      lines.push(`- ${sec.label} (${sec.duration_ms || 0} ms):`);
      for (const e of errs) {
        lines.push(`    • ${e}`);
      }
    }
    lines.push('');
  } else {
    lines.push('Nenhum erro encontrado nas telas e botões testados.');
    lines.push('');
  }

  lines.push('DETALHAMENTO POR SEÇÃO:');
  for (const sec of uiAudit.sections) {
    const statusLabel = sec.status === 'ok' ? 'OK' : 'ERRO';
    lines.push(`- [${statusLabel}] ${sec.label} — ${sec.buttons_tested || 0} botão(ões) — ${sec.duration_ms || 0} ms`);
  }

  return lines.join('\n');
}

export default function UiAuditResultsSection({
  uiAudit,
  cardBg,
  cardBorder,
  textColor,
  subTextColor,
}) {
  const { addToast } = useToast();
  const [copied, setCopied] = useState(false);

  if (!uiAudit || !Array.isArray(uiAudit.sections) || uiAudit.sections.length === 0) {
    return null;
  }

  const handleCopyReport = async () => {
    const text = buildUiAuditCopyText(uiAudit);
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      }
      setCopied(true);
      addToast('Relatório da auditoria copiado para a área de transferência!', 'success');
      setTimeout(() => setCopied(false), 2500);
    } catch {
      addToast('Não foi possível copiar o relatório.', 'error');
    }
  };

  return (
    <div
      data-testid="ui-audit-results-section"
      style={{
        backgroundColor: cardBg,
        border: cardBorder,
        borderRadius: '14px',
        padding: '18px 20px',
        marginBottom: '20px',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '10px',
          marginBottom: '12px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <LayoutGrid size={17} color="#10b981" />
          <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
            Auditoria de Telas & Botões da Barra Lateral
          </h3>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '12.5px', color: subTextColor }}>
            {uiAudit.passed_sections}/{uiAudit.total_sections} telas OK • {uiAudit.total_buttons_tested} botões testados •{' '}
            {Math.round((uiAudit.duration_ms || 0) / 100) / 10}s
          </span>
          <button
            type="button"
            onClick={handleCopyReport}
            data-testid="copy-ui-audit-report-btn"
            data-audit-ignore="true"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '8px',
              border: cardBorder,
              backgroundColor: copied ? 'rgba(16, 185, 129, 0.16)' : 'rgba(56, 189, 248, 0.12)',
              color: copied ? '#10b981' : '#38bdf8',
              fontSize: '12px',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            {copied ? <Check size={14} /> : <Copy size={14} />}
            <span>{copied ? 'Copiado!' : 'Copiar Relatório'}</span>
          </button>
        </div>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
          <thead>
            <tr style={{ borderBottom: cardBorder, color: subTextColor, textAlign: 'left' }}>
              <th style={{ padding: '8px 10px' }}>Seção (Barra Lateral)</th>
              <th style={{ padding: '8px 10px' }}>Botões Testados</th>
              <th style={{ padding: '8px 10px' }}>Tempo</th>
              <th style={{ padding: '8px 10px' }}>Status</th>
            </tr>
          </thead>
          <tbody>
            {uiAudit.sections.map((sec) => {
              const isOk = sec.status === 'ok';
              const allErrors = [...(sec.api_errors || []), ...(sec.js_errors || [])];
              return (
                <tr key={sec.id} style={{ borderBottom: cardBorder }} data-testid={`ui-audit-row-${sec.id}`}>
                  <td style={{ padding: '10px', fontWeight: 600, color: textColor }}>
                    <div>{sec.label}</div>
                    {allErrors.length > 0 && (
                      <div style={{ marginTop: '4px', fontSize: '11.5px', color: '#f87171', fontWeight: 500 }}>
                        {allErrors.map((err, i) => (
                          <div key={i}>• {err}</div>
                        ))}
                      </div>
                    )}
                  </td>
                  <td style={{ padding: '10px', color: subTextColor }}>
                    {sec.buttons_tested || 0}
                  </td>
                  <td style={{ padding: '10px', fontWeight: 600, color: textColor }}>
                    {sec.duration_ms || 0} ms
                  </td>
                  <td style={{ padding: '10px' }}>
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '5px',
                        padding: '3px 10px',
                        borderRadius: '999px',
                        fontSize: '11.5px',
                        fontWeight: 700,
                        backgroundColor: isOk ? 'rgba(16, 185, 129, 0.14)' : 'rgba(239, 68, 68, 0.16)',
                        color: isOk ? '#10b981' : '#ef4444',
                      }}
                    >
                      {isOk ? <CheckCircle2 size={13} /> : <XCircle size={13} />}
                      <span>{isOk ? 'OK' : `${allErrors.length} erro(s)`}</span>
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
