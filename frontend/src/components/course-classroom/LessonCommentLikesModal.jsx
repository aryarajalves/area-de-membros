import React, { useState, useEffect, useCallback } from 'react';
import { Heart, X, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

export default function LessonCommentLikesModal({ isOpen, onClose, commentId }) {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);

  const fetchLikes = useCallback(async (targetPage = 1) => {
    if (!commentId) return;
    setLoading(true);
    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch(
        `/api/v1/courses/comments/${commentId}/likes?page=${targetPage}&limit=10`,
        { headers: token ? { Authorization: `Bearer ${token}` } : {} }
      );
      if (!res.ok) throw new Error('Erro ao carregar quem curtiu.');
      const data = await res.json();
      setItems(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
      setPage(data.page || 1);
    } catch (err) {
      addToast(err.message || 'Erro ao carregar curtidas.', 'error');
    } finally {
      setLoading(false);
    }
  }, [commentId, addToast]);

  useEffect(() => {
    if (isOpen) fetchLikes(1);
  }, [isOpen, fetchLikes]);

  if (!isOpen) return null;

  return (
    <div
      style={{
        position: 'fixed', inset: 0, backgroundColor: 'rgba(0, 0, 0, 0.72)',
        backdropFilter: 'blur(4px)', display: 'flex', alignItems: 'center',
        justifyContent: 'center', zIndex: 999999, padding: '16px',
      }}
      data-testid="comment-likes-modal"
    >
      <div
        style={{
          backgroundColor: '#161b24', border: '1px solid rgba(255, 255, 255, 0.1)',
          borderRadius: '14px', width: '100%', maxWidth: '480px', maxHeight: '85vh',
          display: 'flex', flexDirection: 'column', overflow: 'hidden',
          boxShadow: '0 24px 48px rgba(0, 0, 0, 0.6)',
        }}
      >
        <div style={{ padding: '16px 20px', borderBottom: '1px solid rgba(255, 255, 255, 0.08)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Heart size={16} color="#ef4444" fill="#ef4444" />
            <h3 style={{ margin: 0, fontSize: '15.5px', fontWeight: 700, color: '#f8fafc' }}>
              Quem curtiu ({total})
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            data-testid="close-comment-likes-modal-btn"
            style={{
              background: 'rgba(255, 255, 255, 0.06)', border: '1px solid rgba(255, 255, 255, 0.12)',
              color: '#cbd5e1', borderRadius: '8px', padding: '6px 12px',
              fontSize: '12px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '5px',
            }}
          >
            <X size={14} />
            <span>Fechar</span>
          </button>
        </div>

        <div style={{ padding: '16px 20px', overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {loading ? (
            <div style={{ padding: '28px 0', textAlign: 'center', color: '#94a3b8', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
              <Loader2 size={18} className="spin" />
              <span>Carregando...</span>
            </div>
          ) : items.length === 0 ? (
            <div style={{ padding: '28px 0', textAlign: 'center', color: '#94a3b8', fontSize: '13px' }}>
              Nenhuma curtida registrada neste comentário.
            </div>
          ) : (
            items.map((u) => (
              <div
                key={u.id}
                data-testid={`comment-like-user-${u.user_id}`}
                style={{
                  padding: '9px 12px', borderRadius: '10px',
                  backgroundColor: 'rgba(255, 255, 255, 0.03)', border: '1px solid rgba(255, 255, 255, 0.07)',
                  display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
                  <div style={{ width: '32px', height: '32px', borderRadius: '50%', backgroundColor: 'rgba(239,68,68,0.16)', color: '#f87171', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 700, fontSize: '12.5px', overflow: 'hidden', flexShrink: 0 }}>
                    {u.user_avatar ? (
                      <img src={u.user_avatar} alt={u.user_name} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                    ) : (
                      (u.user_name || 'A').charAt(0).toUpperCase()
                    )}
                  </div>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: '13px', fontWeight: 600, color: '#f8fafc', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{u.user_name}</div>
                    <div style={{ fontSize: '11.5px', color: '#94a3b8', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{u.user_email}</div>
                  </div>
                </div>
                {u.created_at && (
                  <span style={{ fontSize: '11px', color: '#64748b', flexShrink: 0 }}>
                    {new Date(u.created_at).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' })}
                  </span>
                )}
              </div>
            ))
          )}
        </div>

        {!loading && items.length > 0 && (
          <div style={{ padding: '12px 20px', borderTop: '1px solid rgba(255, 255, 255, 0.08)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '12px', color: '#94a3b8' }}>Página {page} de {totalPages}</span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button type="button" disabled={page <= 1} onClick={() => fetchLikes(page - 1)} className="secondary-btn" style={{ padding: '4px 10px', fontSize: '12px' }}>
                <ChevronLeft size={14} /> Anterior
              </button>
              <button type="button" disabled={page >= totalPages} onClick={() => fetchLikes(page + 1)} className="secondary-btn" style={{ padding: '4px 10px', fontSize: '12px' }}>
                Próxima <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
