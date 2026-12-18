import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Brain, Clock, CheckCircle2, Loader2, Sparkles } from 'lucide-react';

const STEPS = [
  'Lendo transcrição e resumo da aula...',
  'Estruturando pilares e conexões com IA...',
  'Montando mapa mental interativo e salvando anexo...',
];

export default function MindmapGeneratingModal({ isOpen }) {
  const [elapsedMs, setElapsedMs] = useState(0);

  useEffect(() => {
    if (!isOpen) {
      setElapsedMs(0);
      return undefined;
    }
    const start = Date.now();
    const timer = setInterval(() => {
      setElapsedMs(Date.now() - start);
    }, 100);
    return () => clearInterval(timer);
  }, [isOpen]);

  if (!isOpen) return null;

  const totalTenths = Math.floor(elapsedMs / 100);
  const secs = Math.floor(totalTenths / 10);
  const tenths = totalTenths % 10;
  const mins = Math.floor(secs / 60);
  const remSecs = secs % 60;
  const formattedTime = `${String(mins).padStart(2, '0')}:${String(remSecs).padStart(2, '0')}.${tenths}`;

  const activeStepIdx = elapsedMs < 2500 ? 0 : elapsedMs < 7000 ? 1 : 2;
  const progressPct = Math.min(92, Math.max(15, Math.round((elapsedMs / 12000) * 85 + 15)));

  const modalNode = (
    <div
      data-testid="mindmap-generating-modal"
      role="dialog"
      aria-modal="true"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.76)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 999999,
        padding: '16px',
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '460px',
          backgroundColor: '#111622',
          border: '1px solid rgba(168, 85, 247, 0.35)',
          borderRadius: '18px',
          padding: '24px',
          boxShadow: '0 24px 60px rgba(0, 0, 0, 0.65), 0 0 36px rgba(147, 51, 234, 0.16)',
          display: 'flex',
          flexDirection: 'column',
          gap: '18px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div
              style={{
                width: '44px',
                height: '44px',
                borderRadius: '12px',
                background: 'linear-gradient(135deg, rgba(168, 85, 247, 0.25) 0%, rgba(99, 102, 241, 0.25) 100%)',
                border: '1px solid rgba(168, 85, 247, 0.45)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Brain size={22} color="#c084fc" />
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 700, color: '#f8fafc' }}>
                Gerando Mapa Mental com IA...
              </h3>
              <p style={{ margin: '2px 0 0', fontSize: '12.5px', color: '#94a3b8' }}>
                Sintetizando conceitos da aula em diagrama interativo
              </p>
            </div>
          </div>

          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '5px',
              padding: '5px 10px',
              borderRadius: '999px',
              backgroundColor: 'rgba(168, 85, 247, 0.14)',
              border: '1px solid rgba(168, 85, 247, 0.35)',
              color: '#d8b4fe',
              fontSize: '12px',
              fontWeight: 700,
              fontVariantNumeric: 'tabular-nums',
              flexShrink: 0,
            }}
          >
            <Clock size={12} />
            <span>{formattedTime}</span>
          </div>
        </div>

        {/* Barra de Progresso */}
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: '#cbd5e1', marginBottom: '6px' }}>
            <span>Etapa {activeStepIdx + 1} de {STEPS.length}</span>
            <span style={{ color: '#c084fc', fontWeight: 700 }}>{progressPct}%</span>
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
              style={{
                width: `${progressPct}%`,
                height: '100%',
                borderRadius: '999px',
                background: 'linear-gradient(90deg, #9333ea 0%, #6366f1 100%)',
                transition: 'width 0.3s ease',
              }}
            />
          </div>
        </div>

        {/* Etapas */}
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
            backgroundColor: 'rgba(15, 23, 42, 0.55)',
            border: '1px solid rgba(255, 255, 255, 0.07)',
            borderRadius: '12px',
            padding: '12px 14px',
          }}
        >
          {STEPS.map((label, idx) => {
            const isDone = idx < activeStepIdx;
            const isCurrent = idx === activeStepIdx;
            return (
              <div
                key={label}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  fontSize: '12.5px',
                  color: isDone ? '#4ade80' : isCurrent ? '#f8fafc' : '#64748b',
                  fontWeight: isCurrent ? 600 : 400,
                }}
              >
                {isDone ? (
                  <CheckCircle2 size={15} color="#4ade80" style={{ flexShrink: 0 }} />
                ) : isCurrent ? (
                  <Loader2 size={15} color="#c084fc" className="spin" style={{ flexShrink: 0 }} />
                ) : (
                  <Sparkles size={14} color="#475569" style={{ flexShrink: 0 }} />
                )}
                <span>{label}</span>
              </div>
            );
          })}
        </div>

        <p style={{ margin: 0, fontSize: '12px', color: '#94a3b8', textAlign: 'center' }}>
          Aguarde alguns segundos — o pop-up fecha automaticamente assim que o mapa estiver pronto.
        </p>
      </div>
    </div>
  );

  return typeof document !== 'undefined' ? createPortal(modalNode, document.body) : modalNode;
}
