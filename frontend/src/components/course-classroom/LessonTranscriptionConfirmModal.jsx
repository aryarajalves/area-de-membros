import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Sparkles, AlertTriangle, Loader2 } from 'lucide-react';

export default function LessonTranscriptionConfirmModal({
  mode,
  loading = false,
  partNumber = null,
  isCurrentPartUntranscribed = false,
  onCancel,
  onConfirm,
}) {
  const isOpen = mode === 'generate' || mode === 'cancel';

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !loading) {
        onCancel?.();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, loading, onCancel]);

  if (!isOpen) return null;

  const isCancelMode = mode === 'cancel';
  const title = isCancelMode
    ? 'Cancelar / Reiniciar Transcrição?'
    : isCurrentPartUntranscribed && partNumber
    ? `Gerar Transcrição da Parte ${partNumber} com IA?`
    : 'Gerar Transcrição com IA?';

  const description = isCancelMode
    ? 'O processamento atual em segundo plano será interrompido e o progresso será zerado. Você poderá iniciar novamente quando quiser.'
    : 'O áudio desta aula será extraído e enviado para a API da OpenAI (Whisper + GPT) para gerar a transcrição, resumo e capítulos, consumindo créditos da sua conta OpenAI.';

  const confirmLabel = isCancelMode ? 'Sim, Cancelar / Reiniciar' : 'Sim, Gerar Transcrição';
  const accentColor = isCancelMode ? '#ef4444' : '#3b82f6';
  const accentBg = isCancelMode ? 'rgba(239, 68, 68, 0.14)' : 'rgba(59, 130, 246, 0.14)';
  const accentBorder = isCancelMode ? 'rgba(239, 68, 68, 0.35)' : 'rgba(59, 130, 246, 0.35)';

  const modalContent = (
    <div
      data-testid="transcription-confirm-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="transcription-confirm-modal-title"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 99999,
        backgroundColor: 'rgba(2, 6, 23, 0.78)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px',
      }}
    >
      <div
        data-testid="transcription-confirm-modal"
        style={{
          width: '100%',
          maxWidth: '440px',
          borderRadius: '16px',
          background: 'linear-gradient(165deg, rgba(15, 23, 42, 0.98) 0%, rgba(9, 13, 24, 0.99) 100%)',
          border: `1px solid ${accentBorder}`,
          boxShadow: '0 24px 60px rgba(0, 0, 0, 0.72)',
          padding: '24px',
          color: '#f8fafc',
          textAlign: 'center',
        }}
      >
        <div
          style={{
            width: '50px',
            height: '50px',
            margin: '0 auto 14px',
            borderRadius: '14px',
            backgroundColor: accentBg,
            border: `1px solid ${accentBorder}`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: accentColor,
          }}
        >
          {isCancelMode ? <AlertTriangle size={24} /> : <Sparkles size={24} />}
        </div>

        <h3
          id="transcription-confirm-modal-title"
          style={{ margin: '0 0 8px 0', fontSize: '17px', fontWeight: 700, color: '#ffffff' }}
        >
          {title}
        </h3>

        <p style={{ margin: '0 0 22px 0', fontSize: '13px', lineHeight: 1.55, color: '#cbd5e1' }}>
          {description}
        </p>

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px' }}>
          <button
            type="button"
            onClick={onCancel}
            disabled={loading}
            data-testid="cancel-transcription-confirm-btn"
            style={{
              flex: 1,
              padding: '10px 14px',
              borderRadius: '10px',
              border: '1px solid rgba(148, 163, 184, 0.28)',
              backgroundColor: 'rgba(255, 255, 255, 0.05)',
              color: '#e2e8f0',
              fontSize: '13px',
              fontWeight: 600,
              cursor: loading ? 'not-allowed' : 'pointer',
              opacity: loading ? 0.6 : 1,
            }}
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={loading}
            data-testid="confirm-transcription-action-btn"
            style={{
              flex: 1,
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '6px',
              padding: '10px 14px',
              borderRadius: '10px',
              border: 'none',
              backgroundColor: accentColor,
              color: '#ffffff',
              fontSize: '13px',
              fontWeight: 700,
              cursor: loading ? 'not-allowed' : 'pointer',
              opacity: loading ? 0.75 : 1,
              boxShadow: `0 4px 14px ${accentBg}`,
            }}
          >
            {loading && <Loader2 size={14} className="animate-spin" />}
            <span>{loading ? 'Processando...' : confirmLabel}</span>
          </button>
        </div>
      </div>
    </div>
  );

  if (typeof document !== 'undefined' && document.body) {
    return createPortal(modalContent, document.body);
  }
  return modalContent;
}
