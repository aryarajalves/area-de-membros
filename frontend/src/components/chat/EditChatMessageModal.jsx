import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { Pencil, X, Loader2 } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

const MAX_MESSAGE_LENGTH = 3000;

export default function EditChatMessageModal({
  isOpen,
  message,
  onClose,
  onMessageEdited,
}) {
  const { addToast } = useToast();
  const [text, setText] = useState('');
  const [saving, setSaving] = useState(false);
  const textareaRef = useRef(null);

  useEffect(() => {
    if (isOpen && message) {
      setText(message.message || '');
      setTimeout(() => {
        if (textareaRef.current) {
          textareaRef.current.focus();
          const len = (message.message || '').length;
          textareaRef.current.setSelectionRange(len, len);
        }
      }, 20);
    }
  }, [isOpen, message]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !saving) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, saving, onClose]);

  if (!isOpen || !message) return null;

  const trimmed = text.trim();
  const isUnchanged = trimmed === (message.message || '').trim();

  const handleSubmit = async (e) => {
    if (e) e.preventDefault();
    if (saving) return;
    if (!trimmed) {
      addToast('A mensagem não pode ficar vazia.', 'error');
      return;
    }
    if (isUnchanged) {
      onClose();
      return;
    }

    setSaving(true);
    try {
      const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
      const res = await fetch(`/api/v1/chat/messages/${message.id}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ message: trimmed }),
      });

      if (res.ok) {
        const updated = await res.json();
        const detail = {
          message_id: updated.id,
          parent_id: updated.parent_id,
          message: updated.message,
          edited_at: updated.edited_at,
          is_edited: true,
        };
        window.dispatchEvent(new CustomEvent('chat_message_edited', { detail }));
        if (onMessageEdited) onMessageEdited(detail);
        addToast('Mensagem editada com sucesso!', 'success');
        onClose();
      } else {
        const errData = await res.json().catch(() => ({}));
        addToast(errData.detail || 'Erro ao editar mensagem.', 'error');
      }
    } catch (err) {
      console.error('Erro ao editar mensagem do chat:', err);
      addToast('Erro ao comunicar com o servidor.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const modalContent = (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-chat-message-title"
      data-testid="edit-chat-message-modal"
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
        data-testid="edit-chat-message-dialog"
        style={{
          width: '100%',
          maxWidth: '540px',
          backgroundColor: '#0f172a',
          border: '1px solid rgba(56, 189, 248, 0.35)',
          borderRadius: '16px',
          boxShadow: '0 24px 60px rgba(0, 0, 0, 0.65)',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '16px 20px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div
              style={{
                width: '32px',
                height: '32px',
                borderRadius: '8px',
                backgroundColor: 'rgba(56, 189, 248, 0.14)',
                border: '1px solid rgba(56, 189, 248, 0.3)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#38bdf8',
              }}
            >
              <Pencil size={15} />
            </div>
            <h3
              id="edit-chat-message-title"
              style={{ margin: 0, fontSize: '15.5px', fontWeight: 700, color: '#f8fafc' }}
            >
              Editar Mensagem
            </h3>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            aria-label="Fechar"
            data-testid="close-edit-chat-modal-btn"
            style={{
              background: 'none',
              border: 'none',
              color: '#94a3b8',
              cursor: saving ? 'not-allowed' : 'pointer',
              padding: '4px',
              display: 'inline-flex',
              alignItems: 'center',
              borderRadius: '6px',
            }}
          >
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} autoComplete="off" style={{ padding: '18px 20px' }}>
          <textarea
            ref={textareaRef}
            name="chat_message_edit_body"
            autoComplete="off"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                e.preventDefault();
                handleSubmit();
              }
            }}
            maxLength={MAX_MESSAGE_LENGTH}
            rows={5}
            placeholder="Digite o novo texto da mensagem..."
            data-testid="edit-chat-message-textarea"
            style={{
              width: '100%',
              boxSizing: 'border-box',
              backgroundColor: '#1e293b',
              color: '#f8fafc',
              border: '1px solid rgba(148, 163, 184, 0.25)',
              borderRadius: '10px',
              padding: '12px 14px',
              fontSize: '0.9rem',
              lineHeight: 1.5,
              resize: 'vertical',
              outline: 'none',
              fontFamily: 'inherit',
            }}
          />

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginTop: '8px',
              fontSize: '11.5px',
              color: '#64748b',
            }}
          >
            <span>Dica: pressione Ctrl+Enter para salvar rápido</span>
            <span>{text.length} / {MAX_MESSAGE_LENGTH}</span>
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'flex-end',
              gap: '10px',
              marginTop: '16px',
            }}
          >
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              data-testid="cancel-edit-chat-btn"
              style={{
                padding: '9px 16px',
                borderRadius: '9px',
                border: '1px solid rgba(148, 163, 184, 0.25)',
                backgroundColor: 'transparent',
                color: '#cbd5e1',
                fontSize: '13px',
                fontWeight: 600,
                cursor: saving ? 'not-allowed' : 'pointer',
              }}
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving || !trimmed}
              data-testid="save-edit-chat-btn"
              style={{
                padding: '9px 18px',
                borderRadius: '9px',
                border: 'none',
                background: 'linear-gradient(135deg, #2563eb 0%, #0284c7 100%)',
                color: '#ffffff',
                fontSize: '13px',
                fontWeight: 600,
                cursor: saving || !trimmed ? 'not-allowed' : 'pointer',
                opacity: saving || !trimmed ? 0.6 : 1,
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
              }}
            >
              {saving && <Loader2 size={14} className="animate-spin" />}
              <span>{saving ? 'Salvando...' : 'Salvar Alterações'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );

  return createPortal(modalContent, document.body);
}
