import React, { useState, useRef } from 'react';
import { Send, Upload, Loader2, X, Maximize2, Minimize2, UploadCloud } from 'lucide-react';
import SupportMediaCaptionModal from './SupportMediaCaptionModal';
import { isVideoMediaUrl } from './SupportReplyItem';

export default function SupportReplyForm({
  replyContent,
  setReplyContent,
  replyImageUrl,
  setReplyImageUrl,
  uploadingImage,
  sendingReply,
  onImageUpload,
  onSubmit,
}) {
  const [isReplyMaximized, setIsReplyMaximized] = useState(false);
  const [isDraggingOver, setIsDraggingOver] = useState(false);
  const [captionModalState, setCaptionModalState] = useState({
    isOpen: false,
    file: null,
    mediaType: 'image',
    uploadedUrl: '',
  });
  const uploadPromiseRef = useRef(null);

  const handleSelectedOrDroppedFile = async (file) => {
    if (!file) return;
    const isVideo = file.type?.startsWith('video/') || /\.(mp4|webm|mov)$/i.test(file.name || '');
    const isImage = file.type?.startsWith('image/') || /\.(png|jpe?g|webp|gif)$/i.test(file.name || '');
    const maxBytes = isVideo ? 50 * 1024 * 1024 : 10 * 1024 * 1024;
    if ((!isVideo && !isImage) || (typeof file.size === 'number' && file.size > maxBytes)) {
      if (onImageUpload) await onImageUpload(file);
      return;
    }

    setCaptionModalState({
      isOpen: true,
      file,
      mediaType: isVideo ? 'video' : 'image',
      uploadedUrl: '',
    });

    if (onImageUpload) {
      const pendingUpload = Promise.resolve(onImageUpload(file));
      uploadPromiseRef.current = pendingUpload;
      try {
        const url = await pendingUpload;
        if (uploadPromiseRef.current === pendingUpload) {
          uploadPromiseRef.current = null;
        }
        if (typeof url === 'string' && url) {
          setCaptionModalState((prev) => ({ ...prev, uploadedUrl: url }));
        } else {
          setCaptionModalState({ isOpen: false, file: null, mediaType: 'image', uploadedUrl: '' });
        }
      } catch {
        if (uploadPromiseRef.current === pendingUpload) {
          uploadPromiseRef.current = null;
        }
        setCaptionModalState({ isOpen: false, file: null, mediaType: 'image', uploadedUrl: '' });
      }
    }
  };

  const handleFileInputChange = async (e) => {
    const file = e.target?.files?.[0];
    if (!file) return;
    await handleSelectedOrDroppedFile(file);
    if (e.target) e.target.value = '';
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isDraggingOver) setIsDraggingOver(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.currentTarget.contains(e.relatedTarget)) return;
    setIsDraggingOver(false);
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDraggingOver(false);
    const files = e.dataTransfer?.files;
    if (files && files.length > 0) {
      await handleSelectedOrDroppedFile(files[0]);
    }
  };

  const handlePaste = async (e) => {
    const items = e.clipboardData?.items;
    if (!items) return;
    for (const item of items) {
      if (item.kind === 'file' && (item.type.startsWith('image/') || item.type.startsWith('video/'))) {
        const file = item.getAsFile();
        if (file) {
          e.preventDefault();
          await handleSelectedOrDroppedFile(file);
          return;
        }
      }
    }
  };

  const effectiveModalMediaUrl = captionModalState.uploadedUrl || replyImageUrl || '';
  const isAttachedVideo = isVideoMediaUrl(replyImageUrl);

  return (
    <div
      data-testid="support-reply-dropzone"
      onDragEnter={handleDragOver}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      style={{
        position: 'relative',
        backgroundColor: isDraggingOver ? 'rgba(14, 116, 144, 0.25)' : 'rgba(30, 41, 59, 0.5)',
        border: isDraggingOver ? '2px dashed #38bdf8' : '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: '12px',
        padding: '16px',
        marginTop: '10px',
        transition: 'all 0.15s ease',
      }}
    >
      {isDraggingOver && (
        <div
          data-testid="support-drag-overlay"
          style={{
            position: 'absolute',
            inset: 0,
            backgroundColor: 'rgba(15, 23, 42, 0.9)',
            backdropFilter: 'blur(4px)',
            borderRadius: '11px',
            zIndex: 20,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: '8px',
            color: '#38bdf8',
            pointerEvents: 'none',
          }}
        >
          <UploadCloud size={32} />
          <span style={{ fontSize: '13.5px', fontWeight: 700, color: '#f8fafc' }}>
            Solte sua mídia aqui para anexar com legenda
          </span>
          <span style={{ fontSize: '11.5px', color: '#94a3b8' }}>
            Imagens (PNG, JPG, WEBP) ou vídeos explicativos (MP4, WEBM, MOV)
          </span>
        </div>
      )}

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '10px', gap: '8px' }}>
        <h4 style={{ fontSize: '14px', fontWeight: 600, color: '#f8fafc', margin: 0 }}>
          Enviar sua resposta
        </h4>
        <button
          type="button"
          onClick={() => setIsReplyMaximized((prev) => !prev)}
          data-testid="toggle-maximize-reply-btn"
          title={isReplyMaximized ? 'Recolher campo de resposta' : 'Maximizar campo de resposta / legenda'}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '5px',
            background: isReplyMaximized ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.06)',
            border: isReplyMaximized ? '1px solid rgba(56, 189, 248, 0.45)' : '1px solid rgba(255, 255, 255, 0.12)',
            color: isReplyMaximized ? '#38bdf8' : '#cbd5e1',
            cursor: 'pointer',
            padding: '4px 10px',
            borderRadius: '6px',
            fontSize: '11.5px',
            fontWeight: 600,
          }}
        >
          {isReplyMaximized ? <Minimize2 size={12} /> : <Maximize2 size={12} />}
          <span>{isReplyMaximized ? 'Recolher' : 'Maximizar'}</span>
        </button>
      </div>

      <form onSubmit={onSubmit}>
        <textarea
          rows={isReplyMaximized ? 10 : 3}
          placeholder="Escreva sua resposta ou explicação para ajudar... (você também pode arrastar e soltar uma mídia aqui)"
          value={replyContent}
          onChange={(e) => setReplyContent(e.target.value)}
          onPaste={handlePaste}
          style={{
            width: '100%',
            padding: '10px 12px',
            borderRadius: '8px',
            backgroundColor: 'rgba(15, 23, 42, 0.8)',
            border: isReplyMaximized ? '1px solid rgba(56, 189, 248, 0.45)' : '1px solid rgba(255, 255, 255, 0.15)',
            color: '#f8fafc',
            fontSize: '13px',
            outline: 'none',
            resize: 'vertical',
            minHeight: isReplyMaximized ? '220px' : '74px',
            lineHeight: '1.5',
            marginBottom: '10px',
          }}
          data-testid="reply-content-input"
        />

        {replyImageUrl && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '10px', flexWrap: 'wrap' }}>
            <div style={{ position: 'relative', display: 'inline-block' }}>
              {isAttachedVideo ? (
                <video
                  src={replyImageUrl}
                  controls
                  style={{ height: '84px', borderRadius: '6px', border: '1px solid rgba(255, 255, 255, 0.2)', backgroundColor: '#020617' }}
                />
              ) : (
                <img
                  src={replyImageUrl}
                  alt="Anexo resposta"
                  style={{ height: '70px', borderRadius: '6px', border: '1px solid rgba(255, 255, 255, 0.2)' }}
                />
              )}
              <button
                type="button"
                onClick={() => setReplyImageUrl('')}
                title="Remover mídia"
                style={{
                  position: 'absolute',
                  top: '-6px',
                  right: '-6px',
                  backgroundColor: '#ef4444',
                  border: 'none',
                  borderRadius: '50%',
                  color: '#fff',
                  width: '18px',
                  height: '18px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <X size={10} />
              </button>
            </div>
            <button
              type="button"
              onClick={() =>
                setCaptionModalState({
                  isOpen: true,
                  file: null,
                  mediaType: isAttachedVideo ? 'video' : 'image',
                  uploadedUrl: replyImageUrl,
                })
              }
              data-testid="open-caption-modal-from-preview-btn"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                padding: '6px 10px',
                borderRadius: '7px',
                backgroundColor: 'rgba(56, 189, 248, 0.12)',
                border: '1px solid rgba(56, 189, 248, 0.3)',
                color: '#38bdf8',
                fontSize: '11.5px',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <Maximize2 size={12} />
              <span>Editar / Maximizar Legenda</span>
            </button>
          </div>
        )}

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              cursor: uploadingImage ? 'not-allowed' : 'pointer',
              color: '#38bdf8',
              fontSize: '12px',
              fontWeight: 500,
            }}
          >
            <input
              type="file"
              accept="image/png, image/jpeg, image/webp, image/gif, video/mp4, video/webm, video/quicktime"
              onChange={handleFileInputChange}
              disabled={uploadingImage}
              style={{ display: 'none' }}
              data-testid="reply-image-input"
            />
            {uploadingImage ? (
              <>
                <Loader2 size={14} className="spin-animation" />
                <span>Enviando mídia...</span>
              </>
            ) : (
              <>
                <Upload size={14} />
                <span>Anexar ou arrastar mídia (print/vídeo)</span>
              </>
            )}
          </label>

          <button
            type="submit"
            disabled={sendingReply || uploadingImage}
            style={{
              padding: '8px 18px',
              borderRadius: '8px',
              border: 'none',
              background: 'linear-gradient(135deg, #0284c7 0%, #0369a1 100%)',
              color: '#fff',
              fontWeight: 600,
              fontSize: '13px',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              cursor: sendingReply ? 'not-allowed' : 'pointer',
            }}
            data-testid="send-reply-btn"
          >
            {sendingReply ? (
              <>
                <Loader2 size={14} className="spin-animation" />
                <span>Enviando...</span>
              </>
            ) : (
              <>
                <Send size={14} />
                <span>Responder</span>
              </>
            )}
          </button>
        </div>
      </form>

      <SupportMediaCaptionModal
        isOpen={captionModalState.isOpen}
        mediaFile={captionModalState.file}
        mediaUrl={effectiveModalMediaUrl}
        mediaType={captionModalState.mediaType}
        initialCaption={replyContent}
        isUploading={uploadingImage}
        isSending={sendingReply}
        onAttachToDraft={async (caption) => {
          let resolvedUrl = effectiveModalMediaUrl || replyImageUrl;
          if (!resolvedUrl && uploadPromiseRef.current) {
            resolvedUrl = await uploadPromiseRef.current;
          }
          if (!resolvedUrl) return;
          setReplyContent(caption);
          setCaptionModalState((prev) => ({ ...prev, isOpen: false }));
        }}
        onConfirmSend={async (caption) => {
          let resolvedUrl = effectiveModalMediaUrl || replyImageUrl;
          if (!resolvedUrl && uploadPromiseRef.current) {
            resolvedUrl = await uploadPromiseRef.current;
          }
          if (!resolvedUrl) return;
          setReplyContent(caption);
          const sent = await onSubmit(null, caption, resolvedUrl);
          if (sent !== false) {
            setCaptionModalState({ isOpen: false, file: null, mediaType: 'image', uploadedUrl: '' });
          }
        }}
        onCancel={() => {
          setCaptionModalState({ isOpen: false, file: null, mediaType: 'image', uploadedUrl: '' });
        }}
      />
    </div>
  );
}
