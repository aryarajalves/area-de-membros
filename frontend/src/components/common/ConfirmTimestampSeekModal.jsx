import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Clock, Play } from 'lucide-react';

/**
 * Pop-up centralizado de confirmação antes de pular para um minuto/segundo específico da aula
 * ou redirecionar para a aula correspondente.
 * Não fecha ao clicar fora (apenas via Cancelar ou ESC).
 */
export default function ConfirmTimestampSeekModal({
  isOpen,
  timeLabel,
  targetLabel = '',
  isRedirect = false,
  onClose,
  onConfirm,
  isLightBg = false,
}) {
  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        onClose?.();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const modalContent = (
    <div
      data-testid="confirm-timestamp-seek-overlay"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-timestamp-seek-title"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 10000,
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        backdropFilter: 'blur(4px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px',
      }}
    >
      <div
        data-testid="confirm-timestamp-seek-modal"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '420px',
          borderRadius: '16px',
          padding: '22px',
          backgroundColor: isLightBg ? '#ffffff' : '#0f172a',
          border: isLightBg
            ? '1px solid #e2e8f0'
            : '1px solid rgba(168, 85, 247, 0.35)',
          boxShadow: '0 20px 50px rgba(0, 0, 0, 0.6)',
          color: isLightBg ? '#0f172a' : '#f8fafc',
          display: 'flex',
          flexDirection: 'column',
          gap: '14px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '10px',
              backgroundColor: 'rgba(168, 85, 247, 0.16)',
              color: '#c084fc',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <Clock size={18} />
          </div>
          <div>
            <h4
              id="confirm-timestamp-seek-title"
              style={{ margin: 0, fontSize: '15.5px', fontWeight: 700 }}
            >
              {isRedirect ? 'Ir para a aula no minuto indicado?' : 'Ir para este momento da aula?'}
            </h4>
            {targetLabel && (
              <span
                style={{
                  fontSize: '12px',
                  color: isLightBg ? '#64748b' : '#94a3b8',
                  display: 'block',
                  marginTop: '2px',
                }}
              >
                {targetLabel}
              </span>
            )}
          </div>
        </div>

        <p
          data-testid="confirm-timestamp-seek-message"
          style={{
            margin: 0,
            fontSize: '13.5px',
            lineHeight: 1.55,
            color: isLightBg ? '#334155' : '#cbd5e1',
          }}
        >
          {isRedirect ? (
            <>
              Você será redirecionado para a aula no minuto{' '}
              <strong style={{ color: '#c084fc' }}>{timeLabel}</strong>. O vídeo ficará{' '}
              <strong>pausado</strong> aguardando você dar play.
            </>
          ) : (
            <>
              O vídeo desta aula será posicionado no minuto{' '}
              <strong style={{ color: '#c084fc' }}>{timeLabel}</strong> e ficará{' '}
              <strong>pausado</strong> aguardando você dar play.
            </>
          )}
        </p>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'flex-end',
            gap: '10px',
            marginTop: '4px',
          }}
        >
          <button
            type="button"
            onClick={onClose}
            data-testid="btn-cancel-timestamp-seek"
            style={{
              padding: '9px 15px',
              borderRadius: '8px',
              border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(148, 163, 184, 0.3)',
              backgroundColor: 'transparent',
              color: isLightBg ? '#475569' : '#cbd5e1',
              fontSize: '13px',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={onConfirm}
            data-testid="btn-confirm-timestamp-seek"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '9px 16px',
              borderRadius: '8px',
              border: 'none',
              backgroundColor: '#7c3aed',
              color: '#ffffff',
              fontSize: '13px',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            <Play size={13} />
            <span>Ir para {timeLabel}</span>
          </button>
        </div>
      </div>
    </div>
  );

  return typeof document !== 'undefined' ? createPortal(modalContent, document.body) : modalContent;
}
