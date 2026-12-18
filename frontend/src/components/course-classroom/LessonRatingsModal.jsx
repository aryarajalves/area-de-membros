import React, { useState, useEffect, useCallback } from 'react';
import { Star, X, ChevronLeft, ChevronRight, Loader2 } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

export default function LessonRatingsModal({ isOpen, onClose, courseId, lessonId }) {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);

  const fetchRatings = useCallback(async (targetPage = 1) => {
    if (!courseId || !lessonId) return;
    setLoading(true);
    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch(
        `/api/v1/courses/${courseId}/lessons/${lessonId}/ratings?page=${targetPage}&limit=10`,
        { headers: token ? { Authorization: `Bearer ${token}` } : {} }
      );
      if (!res.ok) throw new Error('Erro ao carregar lista de avaliações.');
      const data = await res.json();
      setItems(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
      setPage(data.page || 1);
    } catch (err) {
      addToast(err.message || 'Erro ao carregar avaliações.', 'error');
    } finally {
      setLoading(false);
    }
  }, [courseId, lessonId, addToast]);

  useEffect(() => {
    if (isOpen) {
      fetchRatings(1);
    }
  }, [isOpen, fetchRatings]);

  if (!isOpen) return null;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.72)',
        backdropFilter: 'blur(4px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 999999,
        padding: '16px',
      }}
      data-testid="lesson-ratings-modal"
    >
      <div
        style={{
          backgroundColor: '#161b24',
          border: '1px solid rgba(255, 255, 255, 0.1)',
          borderRadius: '14px',
          width: '100%',
          maxWidth: '520px',
          maxHeight: '85vh',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          boxShadow: '0 24px 48px rgba(0, 0, 0, 0.6)',
        }}
      >
        {/* Cabeçalho */}
        <div
          style={{
            padding: '16px 20px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div>
            <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 700, color: '#f8fafc' }}>
              Avaliações da Aula ({total})
            </h3>
            <p style={{ margin: '2px 0 0', fontSize: '12px', color: '#94a3b8' }}>
              Alunos que avaliaram esta aula com estrelas
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            data-testid="close-lesson-ratings-modal-btn"
            style={{
              background: 'rgba(255, 255, 255, 0.06)',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              color: '#cbd5e1',
              borderRadius: '8px',
              padding: '6px 12px',
              fontSize: '12px',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '5px',
            }}
          >
            <X size={14} />
            <span>Fechar</span>
          </button>
        </div>

        {/* Lista */}
        <div style={{ padding: '16px 20px', overflowY: 'auto', flex: 1, display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {loading ? (
            <div style={{ padding: '32px 0', textAlign: 'center', color: '#94a3b8', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
              <Loader2 size={18} className="spin" />
              <span>Carregando avaliações...</span>
            </div>
          ) : items.length === 0 ? (
            <div style={{ padding: '32px 0', textAlign: 'center', color: '#94a3b8', fontSize: '13.5px' }}>
              Nenhuma avaliação registrada nesta aula.
            </div>
          ) : (
            items.map((item) => (
              <div
                key={item.id}
                data-testid={`rating-user-row-${item.user_id}`}
                style={{
                  padding: '10px 12px',
                  borderRadius: '10px',
                  backgroundColor: 'rgba(255, 255, 255, 0.03)',
                  border: '1px solid rgba(255, 255, 255, 0.07)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '12px',
                }}
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', width: '100%' }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
                      <div
                        style={{
                          width: '34px',
                          height: '34px',
                          borderRadius: '50%',
                          backgroundColor: 'rgba(16, 185, 129, 0.16)',
                          color: '#34d399',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontWeight: 700,
                          fontSize: '13px',
                          overflow: 'hidden',
                          flexShrink: 0,
                        }}
                      >
                        {item.user_avatar ? (
                          <img src={item.user_avatar} alt={item.user_name} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                        ) : (
                          (item.user_name || 'A').charAt(0).toUpperCase()
                        )}
                      </div>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: '13.5px', fontWeight: 600, color: '#f8fafc', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {item.user_name}
                        </div>
                        <div style={{ fontSize: '11.5px', color: '#94a3b8', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {item.user_email}
                        </div>
                      </div>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', flexShrink: 0, gap: '2px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '2px' }}>
                        {[1, 2, 3, 4, 5].map((s) => (
                          <Star
                            key={s}
                            size={13}
                            color={s <= item.rating ? '#eab308' : '#475569'}
                            fill={s <= item.rating ? '#eab308' : 'none'}
                          />
                        ))}
                      </div>
                      {item.created_at && (
                        <span style={{ fontSize: '11px', color: '#64748b' }} data-testid={`rating-date-${item.user_id}`}>
                          {new Date(
                            item.created_at.endsWith('Z') || item.created_at.includes('+') ? item.created_at : `${item.created_at}Z`
                          ).toLocaleString('pt-BR', {
                            timeZone: 'America/Sao_Paulo',
                            day: '2-digit',
                            month: '2-digit',
                            year: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </span>
                      )}
                    </div>
                  </div>
                  {item.comment && (
                    <div
                      data-testid={`rating-comment-${item.user_id}`}
                      style={{
                        fontSize: '12.5px',
                        color: '#cbd5e1',
                        backgroundColor: 'rgba(15, 23, 42, 0.55)',
                        border: '1px solid rgba(255, 255, 255, 0.06)',
                        borderRadius: '8px',
                        padding: '8px 10px',
                        lineHeight: 1.45,
                      }}
                    >
                      "{item.comment}"
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Paginação */}
        {!loading && items.length > 0 && (
          <div
            style={{
              padding: '12px 20px',
              borderTop: '1px solid rgba(255, 255, 255, 0.08)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '10px',
            }}
          >
            <span style={{ fontSize: '12px', color: '#94a3b8' }}>
              Página {page} de {totalPages}
            </span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => fetchRatings(page - 1)}
                className="secondary-btn"
                style={{ padding: '4px 10px', fontSize: '12px' }}
              >
                <ChevronLeft size={14} /> Anterior
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => fetchRatings(page + 1)}
                className="secondary-btn"
                style={{ padding: '4px 10px', fontSize: '12px' }}
              >
                Próxima <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
