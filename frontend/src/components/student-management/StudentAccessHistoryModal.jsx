import React, { useState, useEffect, useRef } from 'react';
import { History, CheckCircle2, BookOpen, Clock, Loader2, X } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { formatBrasiliaDateTime, formatModuleDisplayLabel } from './studentDateUtils';

export default function StudentAccessHistoryModal({ isOpen, onClose, student, course, isLightBg }) {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [currentPage, setCurrentPage] = useState(1);
  const [serverMeta, setServerMeta] = useState({ paginated: null, total: 0, totalPages: 1 });
  const serverPaginatedRef = useRef(null);
  const PAGE_SIZE = 20;
  const { addToast } = useToast();

  const modalBg = isLightBg ? '#ffffff' : '#0f172a';
  const modalBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.12)';
  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const itemBg = isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.035)';
  const itemBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';

  const studentId = student?.id;
  const courseId = course?.course_id;

  useEffect(() => {
    if (isOpen && studentId && courseId) {
      serverPaginatedRef.current = null;
      setServerMeta({ paginated: null, total: 0, totalPages: 1 });
      setCurrentPage(1);
    }
  }, [isOpen, studentId, courseId]);

  useEffect(() => {
    if (!isOpen || !studentId || !courseId) return;
    if (serverPaginatedRef.current === false) return;

    let cancelled = false;
    setLoading(true);
    const token = localStorage.getItem('auth_token');
    fetch(`/api/v1/students/${studentId}/courses/${courseId}/history?page=${currentPage}&limit=${PAGE_SIZE}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
      .then((res) => {
        if (!res.ok) throw new Error('Falha ao carregar histórico de aulas.');
        return res.json();
      })
      .then((data) => {
        if (cancelled) return;
        if (data && Array.isArray(data.items)) {
          serverPaginatedRef.current = true;
          const totalCount = Number(data.total ?? data.items.length);
          const serverTotalPages = Math.max(1, Number(data.total_pages ?? 1));
          setServerMeta({ paginated: true, total: totalCount, totalPages: serverTotalPages });
          setHistory(data.items);
        } else {
          serverPaginatedRef.current = false;
          const loaded = Array.isArray(data) ? data : [];
          setServerMeta({
            paginated: false,
            total: loaded.length,
            totalPages: Math.max(1, Math.ceil(loaded.length / PAGE_SIZE)),
          });
          setHistory(loaded);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        addToast(err.message, 'error');
        setHistory([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isOpen, studentId, courseId, currentPage, addToast]);

  if (!isOpen || !student || !course) return null;

  const isServerPaginated = serverMeta.paginated === true;
  const totalItems = isServerPaginated ? serverMeta.total : history.length;
  const totalPages = isServerPaginated ? serverMeta.totalPages : (Math.ceil(totalItems / PAGE_SIZE) || 1);
  const paginatedHistory = isServerPaginated
    ? history
    : history.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  const formatDateTime = (dateStr) => formatBrasiliaDateTime(dateStr);

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 9999,
        padding: '16px',
      }}
      data-testid="student-history-modal-overlay"
      onClick={(e) => e.stopPropagation()}
    >
      <div
        style={{
          backgroundColor: modalBg,
          border: modalBorder,
          borderRadius: '16px',
          width: '100%',
          maxWidth: '620px',
          maxHeight: '85vh',
          display: 'flex',
          flexDirection: 'column',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.7)',
          color: textColor,
          padding: '24px',
        }}
        role="dialog"
        aria-modal="true"
        aria-labelledby="student-history-modal-title"
        data-testid="student-history-modal-content"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Topo do Modal */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '18px' }}>
          <div
            style={{
              width: '42px',
              height: '42px',
              borderRadius: '10px',
              backgroundColor: 'rgba(59, 130, 246, 0.15)',
              color: '#3b82f6',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <History size={22} />
          </div>
          <div>
            <h2 id="student-history-modal-title" style={{ margin: 0, fontSize: '1.25rem', fontWeight: 700 }}>
              Histórico de Acesso ao Curso
            </h2>
            <p style={{ margin: '4px 0 0', fontSize: '0.84rem', color: subTextColor }}>
              Aluno: <strong style={{ color: textColor }}>{student.name}</strong> • Curso:{' '}
              <strong style={{ color: '#60a5fa' }}>{course.course_title}</strong>
            </p>
          </div>
        </div>

        {/* Lista Cronológica de Aulas */}
        <div style={{ flex: 1, overflowY: 'auto', marginBottom: '20px', paddingRight: '4px' }}>
          {loading ? (
            <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', padding: '50px 0', color: subTextColor }}>
              <Loader2 size={24} className="animate-spin" style={{ marginRight: '8px' }} />
              Carregando histórico de aulas...
            </div>
          ) : history.length === 0 ? (
            <div
              style={{
                textAlign: 'center',
                padding: '40px 16px',
                backgroundColor: itemBg,
                border: itemBorder,
                borderRadius: '10px',
                color: subTextColor,
                fontSize: '0.88rem',
              }}
              data-testid="empty-history-notice"
            >
              <Clock size={32} style={{ margin: '0 auto 8px', opacity: 0.5 }} />
              <p style={{ margin: 0 }}>O aluno ainda não possui aulas concluídas registradas neste curso.</p>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {paginatedHistory.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    backgroundColor: itemBg,
                    border: itemBorder,
                    borderRadius: '10px',
                    padding: '12px 16px',
                    display: 'flex',
                    alignItems: 'flex-start',
                    justifyContent: 'space-between',
                    gap: '12px',
                  }}
                  data-testid={`history-item-${item.lesson_id}`}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: '10px' }}>
                    <div
                      style={{
                        marginTop: '2px',
                        color: '#34d399',
                        display: 'flex',
                        alignItems: 'center',
                      }}
                    >
                      <CheckCircle2 size={16} />
                    </div>
                    <div>
                      <div style={{ fontSize: '0.9rem', fontWeight: 600, color: textColor }}>
                        {item.lesson_title}
                      </div>
                      {item.module_title && (
                        <div
                          style={{
                            fontSize: '0.78rem',
                            color: subTextColor,
                            marginTop: '2px',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '5px',
                          }}
                          data-testid={`history-module-label-${item.lesson_id}`}
                        >
                          <BookOpen size={13} style={{ opacity: 0.7 }} />
                          <span>{formatModuleDisplayLabel(item.module_title, item.module_order)}</span>
                        </div>
                      )}
                      <div
                        style={{
                          fontSize: '0.78rem',
                          color: '#34d399',
                          marginTop: '4px',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '4px',
                        }}
                      >
                        <Clock size={12} />
                        <span>Assistiu a aula completa em {formatDateTime(item.completed_at || item.updated_at)}</span>
                      </div>
                    </div>
                  </div>

                  <span
                    style={{
                      padding: '2px 8px',
                      borderRadius: '999px',
                      fontSize: '0.72rem',
                      fontWeight: 600,
                      backgroundColor: 'rgba(16, 185, 129, 0.15)',
                      color: '#34d399',
                      border: '1px solid rgba(16, 185, 129, 0.3)',
                      whiteSpace: 'nowrap',
                    }}
                  >
                    Concluída
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Paginação do Histórico (se houver mais de 20 itens) */}
        {totalItems > PAGE_SIZE && (
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              padding: '10px 0',
              marginBottom: '16px',
              borderTop: isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)',
              fontSize: '0.82rem',
              color: subTextColor,
              flexWrap: 'wrap',
              gap: '8px',
            }}
            data-testid="history-pagination-bar"
          >
            <div>
              Exibindo <strong>{(currentPage - 1) * PAGE_SIZE + 1}–{Math.min(currentPage * PAGE_SIZE, totalItems)}</strong> de{' '}
              <strong>{totalItems}</strong> aulas concluídas
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <button
                type="button"
                disabled={currentPage <= 1}
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                style={{
                  padding: '5px 12px',
                  borderRadius: '6px',
                  border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(255, 255, 255, 0.15)',
                  backgroundColor: 'transparent',
                  color: textColor,
                  cursor: currentPage <= 1 ? 'not-allowed' : 'pointer',
                  opacity: currentPage <= 1 ? 0.4 : 1,
                  fontSize: '0.8rem',
                }}
                data-testid="prev-history-page-btn"
              >
                Anterior
              </button>
              <span>
                Página <strong>{currentPage}</strong> de <strong>{totalPages}</strong>
              </span>
              <button
                type="button"
                disabled={currentPage >= totalPages}
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                style={{
                  padding: '5px 12px',
                  borderRadius: '6px',
                  border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(255, 255, 255, 0.15)',
                  backgroundColor: 'transparent',
                  color: textColor,
                  cursor: currentPage >= totalPages ? 'not-allowed' : 'pointer',
                  opacity: currentPage >= totalPages ? 0.4 : 1,
                  fontSize: '0.8rem',
                }}
                data-testid="next-history-page-btn"
              >
                Próxima
              </button>
            </div>
          </div>
        )}

        {/* Rodapé com 1 botão para fechar */}
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button
            type="button"
            onClick={onClose}
            style={{
              padding: '9px 22px',
              backgroundColor: isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.08)',
              color: textColor,
              border: 'none',
              borderRadius: '8px',
              fontSize: '0.88rem',
              fontWeight: 500,
              cursor: 'pointer',
            }}
            data-testid="close-history-modal-btn"
          >
            Fechar
          </button>
        </div>
      </div>
    </div>
  );
}
