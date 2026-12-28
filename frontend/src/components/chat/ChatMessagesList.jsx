import React, { useEffect, useRef, useState } from 'react';
import { Sparkles, Loader2, ArrowDown } from 'lucide-react';
import ChatMessageItem from './ChatMessageItem';
import ChatDateSeparator from './ChatDateSeparator';
import { isSameDay } from './chatDateUtils';

const NEAR_BOTTOM_THRESHOLD_PX = 120;

export default function ChatMessagesList({
  messages = [],
  loading = false,
  currentUser,
  selectedChannel,
  onEditMessage,
  onDeleteMessage,
  onToggleLike,
  onToggleFavorite,
  onTogglePin,
  onOpenThread,
  onViewLikes,
  highlightedMessageId = null,
}) {
  const containerRef = useRef(null);
  const bottomRef = useRef(null);
  const prevChannelIdRef = useRef(null);
  const prevMessagesCountRef = useRef(0);
  const prevLastMessageIdRef = useRef(null);
  const isNearBottomRef = useRef(true);
  const [unreadNewCount, setUnreadNewCount] = useState(0);

  const handleScroll = () => {
    const el = containerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const nearBottom = distanceFromBottom <= NEAR_BOTTOM_THRESHOLD_PX;
    isNearBottomRef.current = nearBottom;
    if (nearBottom) {
      setUnreadNewCount(0);
    }
  };

  const scrollToBottomSmooth = () => {
    if (bottomRef.current && typeof bottomRef.current.scrollIntoView === 'function') {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
    isNearBottomRef.current = true;
    setUnreadNewCount(0);
  };

  // Scroll inteligente:
  // 1) Carga inicial / troca de canal -> rola direto ('auto')
  // 2) Nova mensagem do próprio usuário ou usuário já no fim do chat -> rola suavemente ('smooth')
  // 3) Nova mensagem de outro usuário enquanto usuário lê histórico acima -> não rola e exibe botão discreto
  // 4) Curtir/reagir, favoritar, fixar ou excluir -> nunca mexe no scroll
  useEffect(() => {
    if (loading || !bottomRef.current || typeof bottomRef.current.scrollIntoView !== 'function') {
      return;
    }

    const currentChannelId = selectedChannel?.id || 'default';
    const isChannelChanged = prevChannelIdRef.current !== currentChannelId;
    const isInitialChannelLoad = isChannelChanged || prevMessagesCountRef.current === 0;

    const lastMsg = messages.length > 0 ? messages[messages.length - 1] : null;
    const lastMsgId = lastMsg?.id ?? null;
    const addedCount = messages.length - prevMessagesCountRef.current;
    const isNewMessageAppended =
      !isInitialChannelLoad && addedCount > 0 && lastMsgId !== prevLastMessageIdRef.current;

    if (isInitialChannelLoad) {
      bottomRef.current.scrollIntoView({ behavior: 'auto' });
      isNearBottomRef.current = true;
      setUnreadNewCount(0);
    } else if (isNewMessageAppended) {
      const senderId = lastMsg?.user_id ?? lastMsg?.user?.id;
      const isOwnMessage = Boolean(currentUser?.id && senderId === currentUser.id);
      if (isOwnMessage || isNearBottomRef.current) {
        bottomRef.current.scrollIntoView({ behavior: 'smooth' });
        isNearBottomRef.current = true;
        setUnreadNewCount(0);
      } else {
        setUnreadNewCount((prev) => prev + addedCount);
      }
    }

    prevChannelIdRef.current = currentChannelId;
    prevMessagesCountRef.current = messages.length;
    prevLastMessageIdRef.current = lastMsgId;
  }, [messages, loading, selectedChannel, currentUser?.id]);

  if (loading) {
    return (
      <div
        data-testid="chat-loading-state"
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#94a3b8',
          gap: '12px',
        }}
      >
        <Loader2 size={32} className="animate-spin" color="#3b82f6" />
        <span style={{ fontSize: '0.875rem' }}>Carregando mensagens da conversa...</span>
      </div>
    );
  }

  if (messages.length === 0) {
    return (
      <div
        data-testid="chat-empty-state"
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#64748b',
          textAlign: 'center',
          padding: '32px 16px',
        }}
      >
        <div
          style={{
            width: '64px',
            height: '64px',
            borderRadius: '50%',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: '16px',
            color: '#3b82f6',
          }}
        >
          <Sparkles size={28} />
        </div>
        <h3
          style={{
            fontSize: '1.125rem',
            fontWeight: 600,
            color: '#f8fafc',
            margin: '0 0 8px',
          }}
        >
          Nenhuma mensagem ainda
        </h3>
        <p
          style={{
            fontSize: '0.875rem',
            color: '#94a3b8',
            maxWidth: '380px',
            margin: 0,
            lineHeight: 1.5,
          }}
        >
          Seja o primeiro a enviar uma mensagem e iniciar a conversa no canal{' '}
          <strong style={{ color: '#ffffff' }}>{selectedChannel?.name || 'Geral'}</strong>!
        </p>
      </div>
    );
  }

  return (
    <div
      style={{
        position: 'relative',
        flex: 1,
        minHeight: 0,
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="chat-messages-container"
        data-testid="chat-messages-list"
        style={{
          flex: 1,
          overflowY: 'auto',
          padding: '20px 24px',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        {messages.map((msg, idx) => {
          const prevMsg = idx > 0 ? messages[idx - 1] : null;
          const showSeparator = !prevMsg || !isSameDay(prevMsg.created_at, msg.created_at);

          return (
            <React.Fragment key={msg.id}>
              {showSeparator && <ChatDateSeparator date={msg.created_at} />}
              <ChatMessageItem
                message={msg}
                currentUser={currentUser}
                onEditMessage={onEditMessage}
                onDeleteMessage={onDeleteMessage}
                onToggleLike={onToggleLike}
                onToggleFavorite={onToggleFavorite}
                onTogglePin={onTogglePin}
                onOpenThread={onOpenThread}
                onViewLikes={onViewLikes}
                isHighlighted={msg.id === highlightedMessageId}
              />
            </React.Fragment>
          );
        })}
        <div ref={bottomRef} style={{ height: '4px' }} />
      </div>

      {unreadNewCount > 0 && (
        <button
          type="button"
          onClick={scrollToBottomSmooth}
          data-testid="chat-new-messages-btn"
          style={{
            position: 'absolute',
            bottom: '14px',
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 15,
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            padding: '7px 14px',
            borderRadius: '999px',
            backgroundColor: 'rgba(15, 23, 42, 0.92)',
            backdropFilter: 'blur(8px)',
            border: '1px solid rgba(59, 130, 246, 0.45)',
            boxShadow: '0 8px 24px rgba(0, 0, 0, 0.45), 0 0 12px rgba(59, 130, 246, 0.2)',
            color: '#93c5fd',
            fontSize: '12px',
            fontWeight: 600,
            cursor: 'pointer',
            transition: 'all 0.15s ease',
          }}
        >
          <ArrowDown size={14} />
          <span>
            {unreadNewCount === 1
              ? 'Nova mensagem'
              : `${unreadNewCount} novas mensagens`}
          </span>
        </button>
      )}
    </div>
  );
}
