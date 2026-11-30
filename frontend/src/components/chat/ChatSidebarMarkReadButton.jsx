import React, { useState } from 'react';
import { CheckCheck, BellRing } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

/**
 * Botão alternável na barra lateral de canais do chat:
 * - Quando há mensagens não lidas nos canais: exibe "Marcar tudo como lido"
 * - Quando todos os canais estão lidos: exibe "Marcar tudo como não lido" para restaurar notificações
 */
export default function ChatSidebarMarkReadButton({ channels = [], onMarkAllRead }) {
  const { addToast } = useToast();
  const [processing, setProcessing] = useState(false);

  const hasUnread = channels.some((c) => (c.unread_count || 0) > 0);

  const handleToggleReadClick = async () => {
    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    if (!token || processing) return;

    setProcessing(true);
    const endpoint = hasUnread
      ? '/api/v1/chat/mark-all-read?scope=all'
      : '/api/v1/chat/mark-all-unread?scope=all';

    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        addToast(errData.detail || 'Não foi possível atualizar o status de leitura.', 'error');
        return;
      }

      const data = await res.json().catch(() => ({}));
      window.dispatchEvent(new CustomEvent('chat_unread_updated'));
      window.dispatchEvent(new CustomEvent('dm_updated'));
      if (onMarkAllRead) onMarkAllRead();

      if (hasUnread) {
        addToast('Todas as conversas foram marcadas como lidas!', 'success');
      } else if ((data?.total_unread || 0) > 0) {
        addToast('Notificações marcadas como não lidas!', 'info');
      } else {
        addToast('Não há mensagens de outros participantes para marcar como não lidas.', 'info');
      }
    } catch (err) {
      console.error('Erro ao atualizar status de leitura do chat:', err);
      addToast('Erro de conexão ao atualizar status de leitura.', 'error');
    } finally {
      setProcessing(false);
    }
  };

  const buttonColors = hasUnread
    ? {
        bg: 'rgba(16, 185, 129, 0.1)',
        border: 'rgba(16, 185, 129, 0.28)',
        color: '#34d399',
      }
    : {
        bg: 'rgba(239, 68, 68, 0.12)',
        border: 'rgba(239, 68, 68, 0.32)',
        color: '#f87171',
      };

  return (
    <button
      type="button"
      onClick={handleToggleReadClick}
      disabled={processing}
      data-testid="chat-mark-all-read-btn"
      title={
        hasUnread
          ? 'Zerar notificações de canais e DMs não lidas'
          : 'Restaurar bolinhas vermelhas de notificação em canais e DMs'
      }
      style={{
        width: '100%',
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: '6px',
        padding: '7px 10px',
        marginBottom: '10px',
        borderRadius: '8px',
        backgroundColor: buttonColors.bg,
        border: `1px solid ${buttonColors.border}`,
        color: buttonColors.color,
        fontSize: '0.75rem',
        fontWeight: 600,
        cursor: processing ? 'not-allowed' : 'pointer',
        transition: 'all 0.15s ease',
      }}
    >
      {hasUnread ? <CheckCheck size={14} /> : <BellRing size={14} />}
      <span>
        {processing
          ? 'Marcando...'
          : hasUnread
            ? 'Marcar tudo como lido'
            : 'Marcar tudo como não lido'}
      </span>
    </button>
  );
}
