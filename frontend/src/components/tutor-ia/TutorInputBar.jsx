import React, { useState, useRef, useEffect } from 'react';
import { Send, Loader2, Sparkles, ImagePlus, X } from 'lucide-react';

const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp', 'image/gif']);
const MAX_IMAGE_SIZE_BYTES = 8 * 1024 * 1024;

export default function TutorInputBar({
  onSendMessage,
  loading = false,
  canAsk = true,
  remainingQuestions = 3,
  totalLimit = 3,
  isSubscriber = false,
  isLightBg = false,
  isInMaintenance = false
}) {
  const [text, setText] = useState('');
  const [selectedImage, setSelectedImage] = useState(null);
  const [imageError, setImageError] = useState('');
  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);

  const isUnlimited = isSubscriber || totalLimit === -1;
  const hasContentToSend = Boolean(text.trim() || selectedImage?.file);

  useEffect(() => {
    return () => {
      if (selectedImage?.previewUrl) {
        URL.revokeObjectURL(selectedImage.previewUrl);
      }
    };
  }, [selectedImage]);

  const attachImageFile = (file) => {
    if (!file) return;
    if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
      setImageError('Envie apenas imagens (JPG, PNG, WEBP ou GIF).');
      return;
    }
    if (file.size > MAX_IMAGE_SIZE_BYTES) {
      setImageError('A imagem deve ter no máximo 8 MB.');
      return;
    }
    setImageError('');
    if (selectedImage?.previewUrl) {
      URL.revokeObjectURL(selectedImage.previewUrl);
    }
    const previewUrl = URL.createObjectURL(file);
    setSelectedImage({ file, previewUrl });
  };

  const handleRemoveImage = () => {
    if (selectedImage?.previewUrl) {
      URL.revokeObjectURL(selectedImage.previewUrl);
    }
    setSelectedImage(null);
    setImageError('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      attachImageFile(file);
    }
    e.target.value = '';
  };

  const handlePaste = (e) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (const item of items) {
      if (item.type && item.type.startsWith('image/')) {
        const pastedFile = item.getAsFile();
        if (pastedFile) {
          e.preventDefault();
          attachImageFile(pastedFile);
          break;
        }
      }
    }
  };

  const handleSend = () => {
    if (!hasContentToSend || loading || !canAsk || isInMaintenance) return;
    onSendMessage(text.trim(), selectedImage?.file || null);
    setText('');
    setImageError('');
    if (selectedImage?.previewUrl) {
      URL.revokeObjectURL(selectedImage.previewUrl);
    }
    setSelectedImage(null);
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleChange = (e) => {
    setText(e.target.value);
    e.target.style.height = 'auto';
    e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`;
  };

  return (
    <div
      data-testid="tutor-input-bar-container"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '8px',
        padding: '12px 14px',
        borderRadius: '12px',
        backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.03)',
        border: `1px solid ${isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.08)'}`,
        marginTop: '10px'
      }}
    >
      {/* Topo da barra: Badge de cota restante ou status de assinante */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11.5px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <Sparkles size={12} color={isInMaintenance ? '#f59e0b' : (isUnlimited ? '#10b981' : '#a855f7')} />
          <span style={{ fontWeight: 600, color: isInMaintenance ? '#f59e0b' : (isUnlimited ? '#10b981' : (isLightBg ? '#475569' : '#cbd5e1')) }}>
            {isInMaintenance
              ? '🛠️ Envio de dúvidas temporariamente pausado para manutenção'
              : (isUnlimited
                ? '✨ Tutor IA Ilimitado Ativo'
                : `🎯 ${remainingQuestions} de ${totalLimit} perguntas gratuitas restantes neste mês`)}
          </span>
        </div>
        {!isInMaintenance && (
          <span style={{ color: isLightBg ? '#94a3b8' : '#64748b', fontSize: '11px' }}>
            Ctrl + Enter para enviar
          </span>
        )}
      </div>

      {/* Preview da imagem/print anexado */}
      {selectedImage && (
        <div
          data-testid="tutor-image-preview"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            padding: '6px 8px',
            borderRadius: '10px',
            backgroundColor: isLightBg ? '#eef2ff' : 'rgba(124, 58, 237, 0.12)',
            border: `1px solid ${isLightBg ? '#c7d2fe' : 'rgba(168, 85, 247, 0.3)'}`,
            width: 'fit-content',
            maxWidth: '100%'
          }}
        >
          <img
            src={selectedImage.previewUrl}
            alt="Prévia da imagem anexada"
            style={{
              width: '48px',
              height: '48px',
              borderRadius: '8px',
              objectFit: 'cover',
              flexShrink: 0
            }}
          />
          <span style={{ fontSize: '12px', color: isLightBg ? '#334155' : '#e2e8f0', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {selectedImage.file.name || 'Print colado'}
          </span>
          <button
            type="button"
            onClick={handleRemoveImage}
            title="Remover imagem"
            aria-label="Remover imagem"
            data-testid="btn-remove-tutor-image"
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: '24px',
              height: '24px',
              borderRadius: '999px',
              border: 'none',
              backgroundColor: 'rgba(239, 68, 68, 0.2)',
              color: '#f87171',
              cursor: 'pointer',
              flexShrink: 0
            }}
          >
            <X size={13} />
          </button>
        </div>
      )}

      {imageError && (
        <span data-testid="tutor-image-error" style={{ fontSize: '11.5px', color: '#f87171', fontWeight: 500 }}>
          {imageError}
        </span>
      )}

      {/* Área de Digitação + Anexo de Imagem + Botão de Envio */}
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: '8px' }}>
        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          onChange={handleFileChange}
          data-testid="input-tutor-image-file"
          style={{ display: 'none' }}
        />

        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={!canAsk || loading || isInMaintenance}
          title="Enviar imagem ou print (ou cole com Ctrl+V)"
          aria-label="Anexar imagem"
          data-testid="btn-attach-tutor-image"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: '36px',
            height: '36px',
            borderRadius: '8px',
            backgroundColor: isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.06)',
            color: (!canAsk || loading || isInMaintenance)
              ? (isLightBg ? '#94a3b8' : '#475569')
              : (isLightBg ? '#475569' : '#cbd5e1'),
            border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.1)'}`,
            cursor: (!canAsk || loading || isInMaintenance) ? 'not-allowed' : 'pointer',
            transition: 'all 0.15s ease',
            flexShrink: 0
          }}
        >
          <ImagePlus size={16} />
        </button>

        <textarea
          ref={textareaRef}
          rows={1}
          disabled={!canAsk || loading || isInMaintenance}
          value={text}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onPaste={handlePaste}
          placeholder={
            isInMaintenance
              ? 'O envio de dúvidas está temporariamente em manutenção preventiva...'
              : (canAsk
                ? 'Tire uma dúvida sobre a aula ou cole um print (Ctrl+V)...'
                : 'Limite gratuito atingido. Desbloqueie o Tutor IA para continuar.')
          }
          data-testid="input-tutor-message"
          style={{
            flex: 1,
            resize: 'none',
            border: 'none',
            outline: 'none',
            backgroundColor: 'transparent',
            color: isLightBg ? '#0f172a' : '#f8fafc',
            fontSize: '13.5px',
            lineHeight: 1.5,
            maxHeight: '120px',
            padding: '6px 0',
            fontFamily: 'inherit'
          }}
        />

        <button
          type="button"
          onClick={handleSend}
          disabled={!hasContentToSend || loading || !canAsk || isInMaintenance}
          data-testid="btn-send-tutor-message"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: '36px',
            height: '36px',
            borderRadius: '8px',
            backgroundColor: (!hasContentToSend || loading || !canAsk || isInMaintenance)
              ? (isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.08)')
              : '#7c3aed',
            color: '#ffffff',
            border: 'none',
            cursor: (!hasContentToSend || loading || !canAsk || isInMaintenance) ? 'not-allowed' : 'pointer',
            transition: 'all 0.15s ease',
            flexShrink: 0
          }}
        >
          {loading ? <Loader2 size={16} className="animate-spin" /> : <Send size={15} />}
        </button>
      </div>
    </div>
  );
}
