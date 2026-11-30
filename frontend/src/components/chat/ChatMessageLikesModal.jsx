import React, { useEffect, useState } from 'react';
import { Heart, X, Loader2, ChevronLeft, ChevronRight, Crown, Shield, GraduationCap } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

const LIKES_PER_PAGE = 10;

/**
 * Popup modal centralizado para exibir quem reagiu/curtiu uma mensagem do chat,
 * com paginação de no máximo 10 pessoas por página.
 * Padrão UI: backdrop escuro translúcido, não fecha ao clicar fora, apenas 1 botão de fechar.
 */
export default function ChatMessageLikesModal({ isOpen, message, onClose }) {
  const { addToast } = useToast();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({
    total_likes: 0,
    page: 1,
    limit: LIKES_PER_PAGE,
    total_pages: 1,
    has_next: false,
    has_prev: false,
    users: [],
  });

  const getAuthToken = () => localStorage.getItem('auth_token') || localStorage.getItem('token');

  useEffect(() => {
    if (isOpen && message?.id) {
      setPage(1);
      setError('');
    }
  }, [isOpen, message?.id]);

  useEffect(() => {
    if (!isOpen || !message?.id) return;

    let isMounted = true;
    const controller = new AbortController();

    const fetchLikes = async () => {
      const token = getAuthToken();
      if (!token) return;
      setLoading(true);
      setError('');
      try {
        const res = await fetch(
          `/api/v1/chat/messages/${message.id}/likes?page=${page}&limit=${LIKES_PER_PAGE}`,
          {
            headers: { Authorization: `Bearer ${token}` },
            signal: controller.signal,
          }
        );
        if (!res.ok) {
          const errJson = await res.json().catch(() => ({}));
          throw new Error(errJson.detail || 'Não foi possível carregar as reações.');
        }
        const json = await res.json();
        if (isMounted) setData(json);
      } catch (err) {
        if (err.name === 'AbortError') return;
        const msg = err.message || 'Erro ao carregar quem reagiu.';
        if (isMounted) {
          setError(msg);
          addToast(msg, 'error');
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    fetchLikes();
    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [isOpen, message?.id, page, addToast]);

  if (!isOpen || !message) return null;

  const getRoleMeta = (role) => {
    if (role === 'superadmin') {
      return { label: 'Super Admin', color: '#c084fc', bg: 'rgba(192, 132, 252, 0.14)', Icon: Crown };
    }
    if (role === 'admin') {
      return { label: 'Admin', color: '#60a5fa', bg: 'rgba(96, 165, 250, 0.14)', Icon: Shield };
    }
    return { label: 'Aluno', color: '#34d399', bg: 'rgba(52, 211, 153, 0.14)', Icon: GraduationCap };
  };

  const startIdx = data.total_likes === 0 ? 0 : (data.page - 1) * LIKES_PER_PAGE + 1;
  const endIdx = Math.min(data.page * LIKES_PER_PAGE, data.total_likes);

  return (
    <div
      data-testid="chat-message-likes-backdrop"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1100,
        backgroundColor: 'rgba(2, 6, 23, 0.78)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px',
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Quem reagiu à mensagem"
        data-testid="chat-message-likes-modal"
        style={{
          width: '100%',
          maxWidth: '440px',
          maxHeight: '82vh',
          backgroundColor: '#0c1322',
          border: '1px solid rgba(239, 68, 68, 0.28)',
          borderRadius: '16px',
          boxShadow: '0 24px 56px rgba(0, 0, 0, 0.7)',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Cabeçalho */}
        <div
          style={{
            padding: '15px 18px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            backgroundColor: '#0f172a',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexShrink: 0,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div
              style={{
                width: '30px',
                height: '30px',
                borderRadius: '8px',
                backgroundColor: 'rgba(239, 68, 68, 0.15)',
                border: '1px solid rgba(239, 68, 68, 0.35)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#f87171',
              }}
            >
              <Heart size={15} fill="#f87171" />
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '14.5px', fontWeight: 700, color: '#f8fafc' }}>
                Quem reagiu
              </h3>
              <span style={{ fontSize: '11.5px', color: '#94a3b8' }}>
                {data.total_likes} {data.total_likes === 1 ? 'pessoa reagiu' : 'pessoas reagiram'}
              </span>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            data-testid="close-likes-modal-btn"
            title="Fechar"
            style={{
              width: '30px',
              height: '30px',
              borderRadius: '8px',
              backgroundColor: 'rgba(255, 255, 255, 0.05)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              color: '#cbd5e1',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <X size={16} />
          </button>
        </div>

        {/* Lista Paginada (máx 10 por página) */}
        <div style={{ flex: 1, overflowY: 'auto', padding: '12px 16px' }}>
          {loading ? (
            <div
              data-testid="likes-modal-loading"
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                padding: '36px 0',
                gap: '8px',
                color: '#94a3b8',
                fontSize: '13px',
              }}
            >
              <Loader2 size={18} className="animate-spin" color="#f87171" />
              <span>Carregando reações...</span>
            </div>
          ) : error ? (
            <div style={{ textAlign: 'center', padding: '28px 12px', color: '#fca5a5', fontSize: '13px' }}>
              {error}
            </div>
          ) : data.users.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '28px 12px', color: '#64748b', fontSize: '13px' }}>
              Nenhuma reação encontrada nesta mensagem.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              {data.users.map((u) => {
                const { label, color, bg, Icon } = getRoleMeta(u.role);
                return (
                  <div
                    key={u.id}
                    data-testid={`like-user-item-${u.id}`}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: '10px',
                      padding: '8px 10px',
                      borderRadius: '10px',
                      backgroundColor: 'rgba(255, 255, 255, 0.03)',
                      border: '1px solid rgba(255, 255, 255, 0.05)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0, flex: 1 }}>
                      <div style={{ position: 'relative', width: '34px', height: '34px', flexShrink: 0 }}>
                        {u.avatar_url ? (
                          <img
                            src={u.avatar_url}
                            alt={u.name}
                            style={{
                              width: '34px',
                              height: '34px',
                              borderRadius: '50%',
                              objectFit: 'cover',
                              border: '1.5px solid rgba(255, 255, 255, 0.14)',
                            }}
                          />
                        ) : (
                          <div
                            style={{
                              width: '34px',
                              height: '34px',
                              borderRadius: '50%',
                              backgroundColor: '#1e293b',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                              fontSize: '13px',
                              fontWeight: 700,
                              color,
                              border: '1.5px solid rgba(255, 255, 255, 0.14)',
                            }}
                          >
                            {u.name ? u.name.charAt(0).toUpperCase() : '?'}
                          </div>
                        )}
                        <span
                          title={u.is_online ? 'Online' : 'Offline'}
                          style={{
                            position: 'absolute',
                            bottom: '-1px',
                            right: '-1px',
                            width: '9px',
                            height: '9px',
                            borderRadius: '50%',
                            backgroundColor: u.is_online ? '#10b981' : '#64748b',
                            border: '2px solid #0c1322',
                          }}
                        />
                      </div>

                      <div style={{ minWidth: 0, flex: 1 }}>
                        <div
                          style={{
                            fontSize: '13px',
                            fontWeight: 600,
                            color: '#f1f5f9',
                            whiteSpace: 'nowrap',
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                          }}
                        >
                          {u.name}
                        </div>
                      </div>
                    </div>

                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '4px',
                        padding: '3px 8px',
                        borderRadius: '999px',
                        fontSize: '11px',
                        fontWeight: 600,
                        backgroundColor: bg,
                        color,
                        flexShrink: 0,
                      }}
                    >
                      <Icon size={11} />
                      <span>{label}</span>
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Rodapé com Paginação (quando houver mais de 1 página) */}
        {data.total_pages > 1 && (
          <div
            data-testid="likes-modal-pagination"
            style={{
              padding: '10px 16px',
              borderTop: '1px solid rgba(255, 255, 255, 0.08)',
              backgroundColor: '#0f172a',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '8px',
              flexShrink: 0,
            }}
          >
            <button
              type="button"
              data-testid="likes-pagination-prev"
              disabled={loading || !data.has_prev}
              onClick={() => data.has_prev && setPage((p) => Math.max(1, p - 1))}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                padding: '5px 10px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 600,
                backgroundColor: data.has_prev ? 'rgba(59, 130, 246, 0.16)' : 'rgba(255, 255, 255, 0.03)',
                border: `1px solid ${data.has_prev ? 'rgba(59, 130, 246, 0.35)' : 'rgba(255, 255, 255, 0.07)'}`,
                color: data.has_prev ? '#93c5fd' : '#475569',
                cursor: data.has_prev && !loading ? 'pointer' : 'not-allowed',
              }}
            >
              <ChevronLeft size={14} />
              <span>Anterior</span>
            </button>

            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '11.5px', fontWeight: 600, color: '#cbd5e1' }}>
                Página {data.page} de {data.total_pages}
              </div>
              <div style={{ fontSize: '10.5px', color: '#64748b' }}>
                Mostrando {startIdx}–{endIdx} de {data.total_likes}
              </div>
            </div>

            <button
              type="button"
              data-testid="likes-pagination-next"
              disabled={loading || !data.has_next}
              onClick={() => data.has_next && setPage((p) => p + 1)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                padding: '5px 10px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 600,
                backgroundColor: data.has_next ? 'rgba(59, 130, 246, 0.16)' : 'rgba(255, 255, 255, 0.03)',
                border: `1px solid ${data.has_next ? 'rgba(59, 130, 246, 0.35)' : 'rgba(255, 255, 255, 0.07)'}`,
                color: data.has_next ? '#93c5fd' : '#475569',
                cursor: data.has_next && !loading ? 'pointer' : 'not-allowed',
              }}
            >
              <span>Próxima</span>
              <ChevronRight size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
