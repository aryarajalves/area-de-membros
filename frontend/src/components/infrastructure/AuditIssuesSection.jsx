import React from 'react';

export default function AuditIssuesSection({
  issuesRef,
  filteredIssues,
  issueFilter,
  onChangeFilter,
  isLightBg,
  cardBg,
  cardBorder,
  textColor,
  subTextColor,
}) {
  return (
    <div
      ref={issuesRef}
      data-testid="audit-issues-section"
      style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '18px 20px', marginBottom: '20px' }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap', gap: '10px' }}>
        <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
          Problemas Detectados ({filteredIssues.length})
        </h3>
        <div style={{ display: 'flex', gap: '6px' }}>
          {['all', 'error', 'warning'].map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => onChangeFilter(f)}
              style={{
                padding: '4px 12px', borderRadius: '999px', fontSize: '12px', fontWeight: 600, cursor: 'pointer',
                border: cardBorder,
                backgroundColor: issueFilter === f ? '#10b981' : 'transparent',
                color: issueFilter === f ? '#fff' : subTextColor,
              }}
            >
              {f === 'all' ? 'Todos' : f === 'error' ? 'Erros' : 'Avisos'}
            </button>
          ))}
        </div>
      </div>

      {filteredIssues.length === 0 ? (
        <div style={{ padding: '20px', textAlign: 'center', color: '#10b981', fontSize: '13.5px', fontWeight: 600 }}>
          Nenhum problema encontrado nesta auditoria!
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {filteredIssues.map((issue, idx) => (
            <div
              key={`${issue.lesson_id || 'c'}-${idx}`}
              style={{
                padding: '10px 14px', borderRadius: '10px', border: cardBorder,
                backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255,255,255,0.02)',
                display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap',
              }}
            >
              <div>
                <div style={{ fontSize: '13px', fontWeight: 700, color: textColor }}>
                  {issue.course_title} → {issue.module_title} → {issue.lesson_title}
                </div>
                <div style={{ fontSize: '12.5px', color: subTextColor, marginTop: '2px' }}>
                  {issue.message}
                </div>
                {issue.recommendation && (
                  <div style={{ fontSize: '12px', color: '#34d399', marginTop: '5px', fontWeight: 500 }} data-testid="audit-issue-recommendation">
                    Como resolver: {issue.recommendation}
                  </div>
                )}
              </div>
              <span style={{
                fontSize: '11px', fontWeight: 700, padding: '3px 9px', borderRadius: '999px',
                backgroundColor: issue.severity === 'error' ? 'rgba(239,68,68,0.16)' : 'rgba(245,158,11,0.16)',
                color: issue.severity === 'error' ? '#ef4444' : '#f59e0b',
              }}>
                {issue.severity === 'error' ? 'Erro Crítico' : 'Aviso'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
