import React, { useState, useEffect } from 'react';
import { X, Send, Image as ImageIcon, Video, Loader2, Maximize2, Minimize2, Check } from 'lucide-react';

export default function SupportMediaCaptionModal({
  isOpen = false,
  mediaFile = null,
  mediaUrl = '',
  mediaType = 'image',
  initialCaption = '',
  isUploading = false,
  isSending = false,
  onConfirmSend,
  onAttachToDraft,
  onCancel,
}) {
  const [caption, setCaption] = useState(initialCaption);
  const [previewSrc, setPreviewSrc] = useState(mediaUrl || '');
  const [isMaximized, setIsMaximized] = useState(false);
  const [isSubmittingAction, setIsSubmittingAction] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setCaption(initialCaption || '');
      setIsMaximized(false);
      setIsSubmittingAction(false);
    }
  }, [isOpen, initialCaption]);

  useEffect(() => {
    if (mediaUrl) {
      setPreviewSrc(mediaUrl);
      return undefined;
    }
    if (mediaFile && typeof URL?.createObjectURL === 'function') {
      const objectUrl = URL.createObjectURL(mediaFile);
      setPreviewSrc(objectUrl);
      return () => {
        if (typeof URL?.revokeObjectURL === 'function') URL.revokeObjectURL(objectUrl);
      };
    }
    setPreviewSrc('');
    return undefined;
  }, [mediaFile, mediaUrl]);

  if (!isOpen) return null;

  const isBusy = isSubmittingAction || isSending;
  const hasMediaCandidate = Boolean(mediaUrl || mediaFile);
  const canConfirmMedia = hasMediaCandidate && !isBusy;
  const effectiveIsVideo = mediaType === 'video' || /\.(mp4|webm|mov)(\?.*)?$/i.test(mediaUrl || mediaFile?.name || '');

  const handleActionClick = async (callback) => {
    if (!canConfirmMedia || !callback) return;
    setIsSubmittingAction(true);
    try {
      await callback(caption);
    } finally {
      setIsSubmittingAction(false);
    }
  };

  return (
    <div
      data-testid="support-media-caption-modal"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.85)',
        backdropFilter: 'blur(6px)',
        zIndex: 100020,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px',
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        data-testid="support-media-caption-panel"
        style={{
          backgroundColor: '#0f172a',
          borderRadius: '16px',
          border: '1px solid rgba(56, 189, 248, 0.25)',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.85)',
          width: '100%',
          maxWidth: isMaximized ? '820px' : '580px',
          maxHeight: '92vh',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column',
          transition: 'max-width 0.2s ease',
        }}
      >
        {/* Cabeçalho */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '14px 18px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            backgroundColor: '#1e293b',
            gap: '10px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
            {effectiveIsVideo ? <Video size={18} color="#38bdf8" /> : <ImageIcon size={18} color="#38bdf8" />}
            <span style={{ fontSize: '14px', fontWeight: 700, color: '#f8fafc', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              Pré-visualização da Mídia e Legenda
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
            <button
              type="button"
              onClick={() => setIsMaximized((prev) => !prev)}
              data-testid="toggle-maximize-caption-btn"
              title={isMaximized ? 'Recolher campo de legenda' : 'Maximizar campo de legenda para escrever melhor'}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                background: isMaximized ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.06)',
                border: isMaximized ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.14)',
                color: isMaximized ? '#38bdf8' : '#cbd5e1',
                cursor: 'pointer',
                padding: '5px 10px',
                borderRadius: '7px',
                fontSize: '12px',
                fontWeight: 600,
              }}
            >
              {isMaximized ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
              <span>{isMaximized ? 'Recolher' : 'Maximizar'}</span>
            </button>
            <button
              type="button"
              onClick={onCancel}
              disabled={isSending}
              data-testid="close-support-caption-modal"
              title="Cancelar e fechar"
              style={{
                background: 'none',
                border: 'none',
                color: '#94a3b8',
                cursor: isSending ? 'not-allowed' : 'pointer',
                padding: '4px',
                borderRadius: '6px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Pré-visualização da mídia */}
        <div
          style={{
            padding: isMaximized ? '10px 16px' : '16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: 'rgba(2, 6, 23, 0.7)',
            maxHeight: isMaximized ? '180px' : '290px',
            overflow: 'hidden',
            position: 'relative',
          }}
        >
          {isUploading && !previewSrc ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#38bdf8', fontSize: '13px', padding: '24px' }}>
              <Loader2 size={18} className="spin-animation" />
              <span>Enviando mídia...</span>
            </div>
          ) : effectiveIsVideo && previewSrc ? (
            <video
              src={previewSrc}
              controls
              playsInline
              data-testid="support-media-caption-preview-video"
              style={{ maxWidth: '100%', maxHeight: isMaximized ? '160px' : '260px', borderRadius: '8px' }}
            />
          ) : previewSrc ? (
            <img
              src={previewSrc}
              alt="Pré-visualização da mídia"
              data-testid="support-media-caption-preview-image"
              style={{ maxWidth: '100%', maxHeight: isMaximized ? '160px' : '260px', borderRadius: '8px', objectFit: 'contain' }}
            />
          ) : (
            <div style={{ color: '#64748b', fontSize: '13px', padding: '24px' }}>Carregando mídia...</div>
          )}
        </div>

        {/* Editor de legenda */}
        <div style={{ padding: '16px', backgroundColor: '#0f172a', display: 'flex', flexDirection: 'column', gap: '10px', flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <label htmlFor="support-media-caption-input" style={{ fontSize: '12.5px', fontWeight: 600, color: '#cbd5e1' }}>
              Legenda / Explicação para enviar ao suporte
            </label>
            <span style={{ fontSize: '11px', color: '#64748b' }}>
              {caption.length} caracteres
            </span>
          </div>

          <textarea
            id="support-media-caption-input"
            value={caption}
            onChange={(e) => setCaption(e.target.value)}
            placeholder="Escreva a legenda ou explicação passo a passo para acompanhar esta mídia..."
            rows={isMaximized ? 10 : 3}
            disabled={isSending}
            autoFocus
            data-testid="support-media-caption-input"
            style={{
              width: '100%',
              padding: '12px',
              borderRadius: '10px',
              backgroundColor: 'rgba(30, 41, 59, 0.85)',
              border: isMaximized ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.14)',
              color: '#f8fafc',
              fontSize: '13.5px',
              lineHeight: '1.55',
              outline: 'none',
              resize: 'vertical',
              minHeight: isMaximized ? '220px' : '84px',
              fontFamily: 'inherit',
            }}
          />

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px', flexWrap: 'wrap', paddingTop: '4px' }}>
            <button
              type="button"
              onClick={() => handleActionClick(onAttachToDraft)}
              disabled={!canConfirmMedia}
              data-testid="apply-caption-draft-btn"
              style={{
                padding: '8px 14px',
                borderRadius: '8px',
                border: '1px solid rgba(255, 255, 255, 0.15)',
                backgroundColor: 'rgba(30, 41, 59, 0.8)',
                color: '#cbd5e1',
                fontSize: '12.5px',
                fontWeight: 600,
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                cursor: !canConfirmMedia ? 'not-allowed' : 'pointer',
                opacity: !canConfirmMedia ? 0.55 : 1,
              }}
            >
              <Check size={14} />
              <span>Aplicar ao Rascunho</span>
            </button>

            <button
              type="button"
              onClick={() => handleActionClick(onConfirmSend)}
              disabled={!canConfirmMedia}
              data-testid="send-support-media-caption-btn"
              style={{
                padding: '9px 18px',
                borderRadius: '8px',
                border: 'none',
                background: 'linear-gradient(135deg, #0284c7 0%, #0369a1 100%)',
                color: '#ffffff',
                fontSize: '13px',
                fontWeight: 600,
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                cursor: !canConfirmMedia ? 'not-allowed' : 'pointer',
                opacity: !canConfirmMedia ? 0.55 : 1,
              }}
            >
              {isBusy ? (
                <>
                  <Loader2 size={14} className="spin-animation" />
                  <span>Enviando resposta...</span>
                </>
              ) : (
                <>
                  <Send size={14} />
                  <span>Enviar para o Suporte</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
