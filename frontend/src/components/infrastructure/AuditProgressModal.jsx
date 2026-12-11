import React, { useEffect, useState } from 'react';
import { Loader2, CheckCircle2, XCircle, ShieldCheck, Clock } from 'lucide-react';

function formatElapsed(ms) {
  const totalSeconds = Math.floor(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const tenths = Math.floor((ms % 1000) / 100);
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${tenths}`;
}

export default function AuditProgressModal({
  isOpen,
  stage,
  message,
  completed = 0,
  total = 0,
  sections = [],
  cardBg = '#161b24',
  cardBorder = '1px solid rgba(255, 255, 255, 0.08)',
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
}) {
  const [elapsedMs, setElapsedMs] = useState(0);

  useEffect(() => {
    if (!isOpen) {
      setElapsedMs(0);
      return undefined;
    }
    const startedAt = Date.now();
    setElapsedMs(0);
    const interval = setInterval(() => {
      setElapsedMs(Date.now() - startedAt);
    }, 100);
    return () => clearInterval(interval);
  }, [isOpen]);

  if (!isOpen) return null;

  const progressPct =
    stage === 'backend'
      ? 15
      : stage === 'saving'
        ? 96
        : total > 0
          ? Math.min(94, 20 + Math.round((completed / total) * 74))
          : 35;

  return (
    <div
      data-testid="audit-progress-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="audit-progress-modal-title"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.78)',
        backdropFilter: 'blur(4px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 99999,
        padding: '16px',
      }}
    >
      <div
        style={{
          backgroundColor: cardBg,
          border: cardBorder,
          borderRadius: '16px',
          padding: '28px',
          maxWidth: '520px',
          width: '100%',
          boxShadow: '0 24px 60px rgba(0, 0, 0, 0.55)',
          color: textColor,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px', marginBottom: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 }}>
            <div
              style={{
                width: '42px',
                height: '42px',
                borderRadius: '12px',
                backgroundColor: 'rgba(16, 185, 129, 0.14)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Loader2 size={22} color="#10b981" className="spin" />
            </div>
            <div style={{ minWidth: 0 }}>
              <h3
                id="audit-progress-modal-title"
                style={{ margin: 0, fontSize: '17px', fontWeight: 700, color: textColor }}
              >
                Auditando a Plataforma...
              </h3>
              <p
                data-testid="audit-progress-message"
                style={{ margin: '4px 0 0', fontSize: '13px', color: subTextColor }}
              >
                {message || 'Executando verificações de integridade e interface...'}
              </p>
            </div>
          </div>

          <div
            data-testid="audit-progress-timer"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 10px',
              borderRadius: '10px',
              backgroundColor: 'rgba(16, 185, 129, 0.12)',
              border: '1px solid rgba(16, 185, 129, 0.3)',
              color: '#34d399',
              fontSize: '13px',
              fontWeight: 700,
              fontVariantNumeric: 'tabular-nums',
              flexShrink: 0,
            }}
          >
            <Clock size={14} />
            <span>{formatElapsed(elapsedMs)}</span>
          </div>
        </div>

        {/* Barra de Progresso */}
        <div style={{ marginTop: '16px', marginBottom: '14px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: subTextColor, marginBottom: '6px' }}>
            <span>
              {stage === 'backend'
                ? 'Etapa 1/3 — Banco, cursos e links'
                : stage === 'ui'
                  ? `Etapa 2/3 — Telas e botões (${completed}/${total})`
                  : 'Etapa 3/3 — Salvando relatório'}
            </span>
            <span style={{ fontWeight: 700, color: '#10b981' }}>{progressPct}%</span>
          </div>
          <div
            style={{
              width: '100%',
              height: '8px',
              borderRadius: '999px',
              backgroundColor: 'rgba(255, 255, 255, 0.08)',
              overflow: 'hidden',
            }}
          >
            <div
              data-testid="audit-progress-bar"
              style={{
                width: `${progressPct}%`,
                height: '100%',
                borderRadius: '999px',
                background: 'linear-gradient(90deg, #10b981, #34d399)',
                transition: 'width 0.3s ease',
              }}
            />
          </div>
        </div>

        {/* Lista ao vivo das telas testadas */}
        {sections.length > 0 && (
          <div
            data-testid="audit-progress-sections-list"
            style={{
              maxHeight: '200px',
              overflowY: 'auto',
              borderRadius: '10px',
              border: cardBorder,
              padding: '8px 10px',
              backgroundColor: 'rgba(0, 0, 0, 0.2)',
              display: 'flex',
              flexDirection: 'column',
              gap: '6px',
              marginBottom: '14px',
            }}
          >
            {sections.map((sec) => (
              <div
                key={sec.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '8px',
                  fontSize: '12.5px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '7px', minWidth: 0 }}>
                  {sec.status === 'ok' ? (
                    <CheckCircle2 size={14} color="#10b981" style={{ flexShrink: 0 }} />
                  ) : (
                    <XCircle size={14} color="#ef4444" style={{ flexShrink: 0 }} />
                  )}
                  <span style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {sec.label}
                  </span>
                </div>
                <span style={{ fontSize: '11.5px', color: subTextColor, flexShrink: 0 }}>
                  {sec.buttons_tested} botão(ões) • {sec.duration_ms} ms
                </span>
              </div>
            ))}
          </div>
        )}

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            fontSize: '11.5px',
            color: subTextColor,
            paddingTop: '10px',
            borderTop: cardBorder,
          }}
        >
          <ShieldCheck size={14} color="#10b981" style={{ flexShrink: 0 }} />
          <span>
            Rodando em segundo plano com proteção contra ações destrutivas. Fecha automaticamente ao concluir.
          </span>
        </div>
      </div>
    </div>
  );
}
