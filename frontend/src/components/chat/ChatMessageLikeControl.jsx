import React from 'react';
import { Heart } from 'lucide-react';

/**
 * Controle de curtida de mensagem do chat:
 * - Clicar no coração alterna curtir/descurtir.
 * - Clicar no contador numérico (quando > 0 e onViewLikes fornecido) abre o popup de quem reagiu.
 */
export default function ChatMessageLikeControl({ message, onToggleLike, onViewLikes }) {
  const likesCount = message?.likes_count || 0;
  const likedByMe = Boolean(message?.liked_by_me);
  const canViewLikes = Boolean(onViewLikes && likesCount > 0);

  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '2px',
      }}
    >
      <button
        type="button"
        onClick={() => onToggleLike && onToggleLike(message.id)}
        title={likedByMe ? 'Descurtir mensagem' : 'Curtir mensagem'}
        data-testid={`like-msg-btn-${message.id}`}
        style={{
          background: 'none',
          border: 'none',
          color: likedByMe ? '#ef4444' : '#64748b',
          cursor: 'pointer',
          display: 'inline-flex',
          alignItems: 'center',
          gap: '4px',
          padding: '2px 4px',
          fontSize: '0.75rem',
          borderRadius: '4px',
          transition: 'all 0.15s ease',
        }}
        onMouseEnter={(e) => {
          if (!likedByMe) e.currentTarget.style.color = '#ef4444';
        }}
        onMouseLeave={(e) => {
          if (!likedByMe) e.currentTarget.style.color = '#64748b';
        }}
      >
        <Heart
          size={13}
          color={likedByMe ? '#ef4444' : 'currentColor'}
          fill={likedByMe ? '#ef4444' : 'none'}
        />
        {!canViewLikes && <span>{likesCount}</span>}
      </button>

      {canViewLikes && (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onViewLikes(message);
          }}
          title="Ver quem reagiu"
          data-testid={`view-likes-btn-${message.id}`}
          style={{
            background: 'none',
            border: 'none',
            color: likedByMe ? '#fca5a5' : '#94a3b8',
            cursor: 'pointer',
            padding: '2px 5px',
            fontSize: '0.75rem',
            fontWeight: 600,
            borderRadius: '4px',
            transition: 'all 0.15s ease',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.backgroundColor = 'rgba(239, 68, 68, 0.14)';
            e.currentTarget.style.color = '#f87171';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.backgroundColor = 'transparent';
            e.currentTarget.style.color = likedByMe ? '#fca5a5' : '#94a3b8';
          }}
        >
          {likesCount}
        </button>
      )}
    </div>
  );
}
