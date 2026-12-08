import React, { useState } from 'react';
import { Trash2, Loader2, Heart, SmilePlus, Reply } from 'lucide-react';
import FeedAudioPlayer from './FeedAudioPlayer';
import { renderTextWithLinks } from '../../utils/linkifyUtils';

const QUICK_COMMENT_EMOJIS = ['❤️', '👍', '😂', '😮', '👏', '🔥'];

export default function FeedCommentItem({
  comment,
  replies = [],
  currentUser,
  deletingCommentId,
  reactingCommentId,
  onDelete,
  onReact,
  onReply,
  isReply = false,
}) {
  const [showEmojiPicker, setShowEmojiPicker] = useState(false);

  const isAuthor = currentUser?.id === comment.user_id;
  const isAdmin = ['admin', 'superadmin'].includes(currentUser?.role);
  const canDelete = isAuthor || isAdmin;
  const isDeleting = deletingCommentId === comment.id;
  const isReacting = reactingCommentId === comment.id;
  const reactions = Array.isArray(comment.reactions) ? comment.reactions : [];
  const hasHeartReacted = reactions.some((r) => r.emoji === '❤️' && r.user_reacted);

  return (
    <div
      className={isReply ? 'feed-comment-reply-wrap' : 'feed-comment-thread-wrap'}
      style={isReply ? { marginLeft: '36px', marginTop: '6px', paddingLeft: '10px', borderLeft: '2px solid rgba(148, 163, 184, 0.2)' } : undefined}
    >
      <div className="feed-comment-item" data-testid={`feed-comment-${comment.id}`}>
        <div className="feed-comment-avatar">
          {comment.user_avatar ? (
            <img src={comment.user_avatar} alt={comment.user_name} />
          ) : (
            <span>{(comment.user_name || 'M').charAt(0).toUpperCase()}</span>
          )}
        </div>
        <div className="feed-comment-body">
          <div className="feed-comment-header">
            <span className="feed-comment-author">{comment.user_name}</span>
            {comment.user_level_badge && (
              <span className="feed-comment-elo-badge" title={comment.user_level_title || 'Nível'}>
                {comment.user_level_badge}
              </span>
            )}
            {comment.user_role === 'superadmin' && (
              <span className="feed-role-badge superadmin">Super Admin</span>
            )}
            {comment.user_role === 'admin' && (
              <span className="feed-role-badge admin">Admin</span>
            )}
            {canDelete && (
              <button
                type="button"
                className="feed-comment-delete-btn"
                onClick={() => onDelete(comment.id)}
                disabled={isDeleting}
                title="Excluir comentário"
                data-testid={`feed-delete-comment-btn-${comment.id}`}
              >
                {isDeleting ? <Loader2 size={12} className="feed-spinner" /> : <Trash2 size={12} />}
              </button>
            )}
          </div>

          {comment.media_type === 'audio' && comment.media_url ? (
            <div className="feed-comment-audio-wrap">
              <FeedAudioPlayer src={comment.media_url} />
            </div>
          ) : comment.media_type === 'gif' && comment.media_url ? (
            <div className="feed-comment-gif-wrap">
              <img src={comment.media_url} alt="GIF" className="feed-comment-gif-img" />
            </div>
          ) : (
            <p className="feed-comment-content">{renderTextWithLinks(comment.content)}</p>
          )}

          {/* Barra de Reações + Responder */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '6px', flexWrap: 'wrap', position: 'relative' }}>
            <button
              type="button"
              disabled={isReacting}
              onClick={() => onReact(comment.id, '❤️')}
              data-testid={`feed-comment-like-btn-${comment.id}`}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                background: 'transparent',
                border: 'none',
                padding: '2px 4px',
                fontSize: '11.5px',
                fontWeight: 600,
                color: hasHeartReacted ? '#f43f5e' : '#94a3b8',
                cursor: isReacting ? 'not-allowed' : 'pointer',
              }}
            >
              <Heart size={12} fill={hasHeartReacted ? '#f43f5e' : 'none'} />
              <span>Curtir</span>
            </button>

            <button
              type="button"
              disabled={isReacting}
              onClick={() => setShowEmojiPicker((prev) => !prev)}
              data-testid={`feed-comment-emoji-picker-btn-${comment.id}`}
              title="Reagir com emoji"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '3px',
                background: 'transparent',
                border: 'none',
                padding: '2px 4px',
                fontSize: '11.5px',
                color: '#94a3b8',
                cursor: isReacting ? 'not-allowed' : 'pointer',
              }}
            >
              <SmilePlus size={12} />
            </button>

            <button
              type="button"
              onClick={() => onReply(comment)}
              data-testid={`feed-comment-reply-btn-${comment.id}`}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                background: 'transparent',
                border: 'none',
                padding: '2px 4px',
                fontSize: '11.5px',
                fontWeight: 600,
                color: '#94a3b8',
                cursor: 'pointer',
              }}
            >
              <Reply size={12} />
              <span>Responder</span>
            </button>

            {reactions.map((r) => (
              <button
                key={r.emoji}
                type="button"
                disabled={isReacting}
                onClick={() => onReact(comment.id, r.emoji)}
                data-testid={`feed-comment-reaction-badge-${comment.id}-${r.emoji}`}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                  padding: '2px 7px',
                  borderRadius: '999px',
                  fontSize: '11px',
                  fontWeight: 600,
                  cursor: 'pointer',
                  backgroundColor: r.user_reacted ? 'rgba(56, 189, 248, 0.16)' : 'rgba(255, 255, 255, 0.05)',
                  border: r.user_reacted ? '1px solid rgba(56, 189, 248, 0.45)' : '1px solid rgba(148, 163, 184, 0.18)',
                  color: r.user_reacted ? '#38bdf8' : '#cbd5e1',
                }}
              >
                <span>{r.emoji}</span>
                <span>{r.count}</span>
              </button>
            ))}

            {showEmojiPicker && (
              <div
                data-testid={`feed-comment-emoji-popover-${comment.id}`}
                style={{
                  position: 'absolute',
                  bottom: '100%',
                  left: 0,
                  marginBottom: '6px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                  padding: '5px 8px',
                  borderRadius: '999px',
                  backgroundColor: '#0f172a',
                  border: '1px solid rgba(148, 163, 184, 0.25)',
                  boxShadow: '0 8px 24px rgba(0, 0, 0, 0.45)',
                  zIndex: 20,
                }}
              >
                {QUICK_COMMENT_EMOJIS.map((emoji) => (
                  <button
                    key={emoji}
                    type="button"
                    onClick={() => {
                      setShowEmojiPicker(false);
                      onReact(comment.id, emoji);
                    }}
                    data-testid={`feed-comment-emoji-opt-${comment.id}-${emoji}`}
                    style={{
                      background: 'transparent',
                      border: 'none',
                      fontSize: '15px',
                      cursor: 'pointer',
                      padding: '2px 4px',
                    }}
                  >
                    {emoji}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {!isReply && replies.length > 0 && (
        <div className="feed-comment-replies-list" data-testid={`feed-comment-replies-${comment.id}`}>
          {replies.map((reply) => (
            <FeedCommentItem
              key={reply.id}
              comment={reply}
              currentUser={currentUser}
              deletingCommentId={deletingCommentId}
              reactingCommentId={reactingCommentId}
              onDelete={onDelete}
              onReact={onReact}
              onReply={onReply}
              isReply={true}
            />
          ))}
        </div>
      )}
    </div>
  );
}
