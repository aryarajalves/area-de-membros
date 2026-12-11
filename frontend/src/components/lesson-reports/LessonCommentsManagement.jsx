import React, { useState, useEffect, useCallback } from 'react';
import {
  MessageSquare, Search, ExternalLink, Heart, CornerDownRight,
  Trash2, Send, ChevronLeft, ChevronRight, RefreshCw, CheckCheck, Clock
} from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import LessonCommentLikesModal from '../course-classroom/LessonCommentLikesModal';

const formatCommentDateTime = (isoStr) => {
  if (!isoStr) return '';
  try {
    const normalized = /Z$|[+-]\d{2}:\d{2}$/.test(isoStr) ? isoStr : `${isoStr}Z`;
    const dt = new Date(normalized);
    if (Number.isNaN(dt.getTime())) return '';
    return new Intl.DateTimeFormat('pt-BR', {
      timeZone: 'America/Sao_Paulo',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(dt);
  } catch {
    return '';
  }
};

export default function LessonCommentsManagement({ bgColor = '#090d16' }) {
  const { addToast } = useToast();
  const isLightBg = ['#f8fafc', '#ffffff', '#f1f5f9'].includes((bgColor || '').toLowerCase());
  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const cardBg = isLightBg ? '#ffffff' : '#161b24';
  const cardBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';

  const [items, setItems] = useState([]);
  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [courseId, setCourseId] = useState('');
  const [statusFilter, setStatusFilter] = useState('unread');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const [replyOpenId, setReplyOpenId] = useState(null);
  const [replyText, setReplyText] = useState('');
  const [submittingReply, setSubmittingReply] = useState(false);
  const [likesModalCommentId, setLikesModalCommentId] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [togglingReadId, setTogglingReadId] = useState(null);

  const getToken = () => localStorage.getItem('auth_token');

  const fetchCourses = useCallback(async () => {
    try {
      const res = await fetch('/api/v1/courses', {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (res.ok) {
        const data = await res.json();
        setCourses(Array.isArray(data) ? data.filter((c) => c.item_type !== 'tool') : []);
      }
    } catch {
      // silencioso
    }
  }, []);

  const fetchComments = useCallback(async (targetPage = 1) => {
    setLoading(true);
    try {
      const params = new URLSearchParams({
        page: String(targetPage),
        limit: '20',
        status: statusFilter,
      });
      if (courseId) params.set('course_id', courseId);
      if (search.trim()) params.set('search', search.trim());

      const res = await fetch(`/api/v1/courses/comments/manage?${params.toString()}`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) throw new Error('Erro ao carregar comentários.');
      const data = await res.json();
      setItems(data.items || []);
      setTotal(data.total || 0);
      setTotalPages(data.total_pages || 1);
      setPage(data.page || 1);
    } catch (err) {
      addToast(err.message || 'Erro ao carregar comentários.', 'error');
    } finally {
      setLoading(false);
    }
  }, [courseId, statusFilter, search, addToast]);

  useEffect(() => {
    fetchCourses();
  }, [fetchCourses]);

  useEffect(() => {
    fetchComments(1);
  }, [fetchComments]);

  const handleToggleLike = async (item) => {
    try {
      const res = await fetch(`/api/v1/courses/${item.course_id}/modules/${item.module_id}/lessons/${item.lesson_id}/comments/${item.id}/like`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) throw new Error('Falha ao curtir comentário.');
      const data = await res.json();
      setItems((prev) => prev.map((c) => (
        c.id === item.id ? { ...c, liked_by_me: data.liked, likes_count: data.likes_count } : c
      )));
    } catch (err) {
      addToast(err.message || 'Erro ao curtir comentário.', 'error');
    }
  };

  const handleToggleRead = async (item) => {
    const nextRead = !item.is_read_by_admin;
    setTogglingReadId(item.id);
    try {
      const res = await fetch(`/api/v1/courses/comments/${item.id}/read`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({ is_read: nextRead }),
      });
      if (!res.ok) throw new Error('Erro ao atualizar status de leitura.');
      const data = await res.json();
      setItems((prev) => {
        if ((statusFilter === 'unread' && data.is_read_by_admin) || (statusFilter === 'read' && !data.is_read_by_admin)) {
          return prev.filter((c) => c.id !== item.id);
        }
        return prev.map((c) => (
          c.id === item.id ? { ...c, is_read_by_admin: data.is_read_by_admin, read_at: data.read_at } : c
        ));
      });
      addToast(nextRead ? 'Comentário marcado como lido.' : 'Comentário marcado como não lido.', 'success');
    } catch (err) {
      addToast(err.message || 'Erro ao atualizar status de leitura.', 'error');
    } finally {
      setTogglingReadId(null);
    }
  };

  const handleSendReply = async (item) => {
    if (!replyText.trim()) return;
    setSubmittingReply(true);
    try {
      const res = await fetch(`/api/v1/courses/${item.course_id}/modules/${item.module_id}/lessons/${item.lesson_id}/comments`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({ content: replyText.trim(), parent_id: item.id }),
      });
      if (!res.ok) throw new Error('Erro ao enviar resposta.');
      addToast('Resposta enviada com sucesso!', 'success');
      setReplyText('');
      setReplyOpenId(null);
      fetchComments(page);
    } catch (err) {
      addToast(err.message || 'Erro ao enviar resposta.', 'error');
    } finally {
      setSubmittingReply(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const res = await fetch(`/api/v1/courses/${deleteTarget.course_id}/modules/${deleteTarget.module_id}/lessons/${deleteTarget.lesson_id}/comments/${deleteTarget.id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (!res.ok) throw new Error('Erro ao excluir comentário.');
      addToast('Comentário excluído.', 'success');
      setDeleteTarget(null);
      fetchComments(page);
    } catch (err) {
      addToast(err.message || 'Erro ao excluir comentário.', 'error');
    } finally {
      setDeleting(false);
    }
  };

  const handleOpenLesson = (item) => {
    window.dispatchEvent(new CustomEvent('app:navigate_tab', { detail: { tab: 'courses' } }));
    setTimeout(() => {
      window.dispatchEvent(new CustomEvent('open_course_lesson', {
        detail: { courseId: item.course_id, moduleId: item.module_id, lessonId: item.lesson_id, activeTab: 'comments' },
      }));
    }, 100);
  };

  const pageSize = 20;
  const startItem = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const endItem = Math.min(page * pageSize, total);

  return (
    <div style={{ maxWidth: '1240px', margin: '0 auto', padding: '20px 32px 48px', color: textColor }} data-testid="lesson-comments-management">
      {/* Cabeçalho e Filtros */}
      <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '18px 22px', marginBottom: '20px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px', marginBottom: '14px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <MessageSquare size={20} color="#10b981" />
            <div>
              <h2 style={{ margin: 0, fontSize: '19px', fontWeight: 700, color: textColor }}>
                Gestão de Comentários das Aulas
              </h2>
              <p style={{ margin: '2px 0 0', fontSize: '13px', color: subTextColor }}>
                Visualize, filtre por curso e responda comentários sem precisar abrir aula por aula.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => fetchComments(page)}
            style={{ background: 'transparent', border: cardBorder, color: subTextColor, borderRadius: '8px', padding: '7px 12px', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '12.5px' }}
          >
            <RefreshCw size={14} />
            <span>Atualizar</span>
          </button>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
          <div style={{ position: 'relative', flex: 1, minWidth: '220px' }}>
            <Search size={15} color={subTextColor} style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)' }} />
            <input
              type="text"
              placeholder="Buscar por comentário, aluno ou aula..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              data-testid="comments-manage-search"
              style={{ width: '100%', boxSizing: 'border-box', backgroundColor: isLightBg ? '#f8fafc' : '#0e1117', color: textColor, border: cardBorder, borderRadius: '8px', padding: '8px 12px 8px 34px', fontSize: '13px' }}
            />
          </div>

          <select
            value={courseId}
            onChange={(e) => setCourseId(e.target.value)}
            data-testid="comments-manage-course-filter"
            style={{ backgroundColor: isLightBg ? '#f8fafc' : '#0e1117', color: textColor, border: cardBorder, borderRadius: '8px', padding: '8px 12px', fontSize: '13px', minWidth: '180px' }}
          >
            <option value="">Todos os Cursos</option>
            {courses.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            data-testid="comments-manage-status-filter"
            style={{ backgroundColor: isLightBg ? '#f8fafc' : '#0e1117', color: textColor, border: cardBorder, borderRadius: '8px', padding: '8px 12px', fontSize: '13px' }}
          >
            <option value="all">Todos os Status</option>
            <option value="unread">Não lidos</option>
            <option value="read">Lidos</option>
            <option value="unanswered">Sem Resposta</option>
            <option value="answered">Respondidos</option>
          </select>
        </div>
      </div>

      {/* Lista de Comentários */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '48px 0', color: subTextColor }}>Carregando comentários...</div>
      ) : items.length === 0 ? (
        <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '48px 20px', textAlign: 'center', color: subTextColor }}>
          Nenhum comentário encontrado com os filtros atuais.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {items.map((item) => {
            const isAnswered = item.replies_count > 0;
            const isRead = Boolean(item.is_read_by_admin);
            const formattedDate = formatCommentDateTime(item.created_at);
            return (
              <div
                key={item.id}
                data-testid={`managed-comment-card-${item.id}`}
                style={{
                  backgroundColor: isRead ? (isLightBg ? '#f8fafc' : 'rgba(22, 27, 36, 0.72)') : cardBg,
                  border: cardBorder,
                  borderLeft: isRead ? '4px solid #10b981' : isAnswered ? '4px solid #38bdf8' : '4px solid #f59e0b',
                  borderRadius: '12px', padding: '16px 20px',
                  opacity: isRead ? 0.92 : 1,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px', marginBottom: '8px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <span style={{
                      fontSize: '11px', fontWeight: 700, padding: '2px 8px', borderRadius: '999px',
                      backgroundColor: isAnswered ? 'rgba(16,185,129,0.14)' : 'rgba(245,158,11,0.14)',
                      color: isAnswered ? '#34d399' : '#fbbf24',
                    }}>
                      {isAnswered ? `Respondido (${item.replies_count})` : 'Sem Resposta'}
                    </span>
                    <span
                      data-testid={`managed-comment-read-badge-${item.id}`}
                      style={{
                        fontSize: '11px', fontWeight: 700, padding: '2px 8px', borderRadius: '999px',
                        display: 'inline-flex', alignItems: 'center', gap: '4px',
                        backgroundColor: isRead ? 'rgba(16,185,129,0.16)' : 'rgba(148,163,184,0.14)',
                        color: isRead ? '#34d399' : subTextColor,
                      }}
                    >
                      {isRead && <CheckCheck size={12} />}
                      <span>{isRead ? 'Lido' : 'Não lido'}</span>
                    </span>
                    <span style={{ fontSize: '12px', color: subTextColor }}>
                      {item.course_title} &gt; {item.module_title} &gt; <strong style={{ color: textColor }}>{item.lesson_title}</strong>
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      disabled={togglingReadId === item.id}
                      onClick={() => handleToggleRead(item)}
                      data-testid={`managed-comment-toggle-read-${item.id}`}
                      style={{
                        background: isRead ? 'rgba(16, 185, 129, 0.14)' : 'rgba(255, 255, 255, 0.05)',
                        border: isRead ? '1px solid rgba(16, 185, 129, 0.35)' : cardBorder,
                        color: isRead ? '#34d399' : textColor,
                        borderRadius: '7px',
                        padding: '4px 10px',
                        fontSize: '11.5px',
                        fontWeight: 600,
                        cursor: togglingReadId === item.id ? 'wait' : 'pointer',
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '5px',
                      }}
                    >
                      <CheckCheck size={13} />
                      <span>{togglingReadId === item.id ? 'Salvando...' : isRead ? 'Lido (desmarcar)' : 'Marcar como lido'}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleOpenLesson(item)}
                      style={{ background: 'rgba(56, 189, 248, 0.1)', border: '1px solid rgba(56, 189, 248, 0.3)', color: '#38bdf8', borderRadius: '7px', padding: '4px 10px', fontSize: '11.5px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '5px' }}
                    >
                      <ExternalLink size={12} />
                      <span>Ir para a Aula</span>
                    </button>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '8px', fontSize: '13px', fontWeight: 600, color: textColor, marginBottom: '4px' }}>
                  <span>{item.user_name} <span style={{ fontWeight: 400, color: subTextColor, fontSize: '12px' }}>({item.user_email})</span></span>
                  {formattedDate && (
                    <span
                      data-testid={`managed-comment-date-${item.id}`}
                      style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '11.5px', fontWeight: 500, color: subTextColor }}
                    >
                      <Clock size={11} />
                      <span>{formattedDate}</span>
                    </span>
                  )}
                </div>
                <p style={{ margin: '0 0 10px', fontSize: '13.5px', color: textColor, whiteSpace: 'pre-wrap', lineHeight: 1.5 }}>
                  {item.content}
                </p>

                {item.replies?.length > 0 && (
                  <div style={{ marginLeft: '14px', paddingLeft: '12px', borderLeft: '2px solid rgba(255,255,255,0.1)', display: 'flex', flexDirection: 'column', gap: '6px', marginBottom: '10px' }}>
                    {item.replies.map((rep) => {
                      const repDate = formatCommentDateTime(rep.created_at);
                      return (
                        <div key={rep.id} style={{ fontSize: '12.5px', color: subTextColor, backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255,255,255,0.03)', padding: '6px 10px', borderRadius: '8px' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', marginBottom: '2px', flexWrap: 'wrap' }}>
                            <strong style={{ color: textColor }}>{rep.user_name}</strong>
                            {repDate && <span style={{ fontSize: '11px', color: subTextColor }}>{repDate}</span>}
                          </div>
                          <div>{rep.content}</div>
                        </div>
                      );
                    })}
                  </div>
                )}

                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px', paddingTop: '8px', borderTop: cardBorder }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <button type="button" onClick={() => handleToggleLike(item)} style={{ background: 'none', border: 'none', color: item.liked_by_me ? '#ef4444' : subTextColor, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '12px', fontWeight: 600 }}>
                      <Heart size={13} fill={item.liked_by_me ? '#ef4444' : 'none'} />
                      <span>{item.likes_count}</span>
                    </button>
                    {item.likes_count > 0 && (
                      <button type="button" onClick={() => setLikesModalCommentId(item.id)} data-testid={`managed-comment-likes-btn-${item.id}`} style={{ background: 'rgba(255,255,255,0.05)', border: cardBorder, borderRadius: '6px', padding: '2px 8px', fontSize: '11px', color: subTextColor, cursor: 'pointer' }}>
                        Ver curtidas
                      </button>
                    )}
                    <button type="button" onClick={() => { setReplyOpenId(replyOpenId === item.id ? null : item.id); setReplyText(''); }} data-testid={`managed-comment-reply-btn-${item.id}`} style={{ background: 'none', border: 'none', color: '#38bdf8', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '12px', fontWeight: 600 }}>
                      <CornerDownRight size={13} />
                      <span>Responder</span>
                    </button>
                  </div>

                  <button type="button" onClick={() => setDeleteTarget(item)} style={{ background: 'transparent', border: 'none', color: '#ef4444', cursor: 'pointer', padding: '4px' }} title="Excluir comentário">
                    <Trash2 size={14} />
                  </button>
                </div>

                {replyOpenId === item.id && (
                  <div style={{ display: 'flex', gap: '8px', marginTop: '10px' }}>
                    <input
                      type="text"
                      placeholder="Escreva sua resposta..."
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      data-testid={`managed-comment-reply-input-${item.id}`}
                      style={{ flex: 1, backgroundColor: isLightBg ? '#f8fafc' : '#0e1117', color: textColor, border: cardBorder, borderRadius: '8px', padding: '8px 12px', fontSize: '13px' }}
                    />
                    <button
                      type="button"
                      disabled={submittingReply || !replyText.trim()}
                      onClick={() => handleSendReply(item)}
                      data-testid={`managed-comment-reply-submit-${item.id}`}
                      style={{ backgroundColor: '#10b981', color: '#fff', border: 'none', borderRadius: '8px', padding: '8px 14px', fontSize: '12.5px', fontWeight: 600, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '5px' }}
                    >
                      <Send size={13} />
                      <span>{submittingReply ? 'Enviando...' : 'Enviar'}</span>
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Paginação */}
      {!loading && items.length > 0 && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '16px', padding: '12px 16px', backgroundColor: cardBg, border: cardBorder, borderRadius: '12px', flexWrap: 'wrap', gap: '10px' }}>
          <span style={{ fontSize: '12.5px', color: subTextColor }}>Exibindo {startItem}–{endItem} de {total} • Página {page} de {totalPages}</span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button type="button" disabled={page <= 1} onClick={() => fetchComments(page - 1)} className="secondary-btn" style={{ padding: '5px 10px', fontSize: '12px' }}>
              <ChevronLeft size={14} /> Anterior
            </button>
            <button type="button" disabled={page >= totalPages} onClick={() => fetchComments(page + 1)} className="secondary-btn" style={{ padding: '5px 10px', fontSize: '12px' }}>
              Próxima <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}

      <LessonCommentLikesModal isOpen={Boolean(likesModalCommentId)} onClose={() => setLikesModalCommentId(null)} commentId={likesModalCommentId} />

      {deleteTarget && (
        <div style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.72)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 999999 }}>
          <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '24px', maxWidth: '400px', width: '90%' }}>
            <h3 style={{ margin: '0 0 8px', fontSize: '17px', color: textColor }}>Excluir Comentário?</h3>
            <p style={{ margin: '0 0 20px', fontSize: '13.5px', color: subTextColor }}>
              Deseja excluir o comentário de {deleteTarget.user_name}? Esta ação não pode ser desfeita.
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <button type="button" className="secondary-btn" onClick={() => setDeleteTarget(null)} disabled={deleting}>Cancelar</button>
              <button type="button" onClick={handleConfirmDelete} disabled={deleting} style={{ backgroundColor: '#ef4444', color: '#fff', border: 'none', borderRadius: '8px', padding: '8px 16px', fontWeight: 600, cursor: 'pointer' }}>
                {deleting ? 'Excluindo...' : 'Excluir'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
