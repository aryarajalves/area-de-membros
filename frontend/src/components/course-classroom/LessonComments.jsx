import React, { useState, useEffect, useCallback, useRef } from 'react';
import { MessageSquare } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { ConfirmDeleteModal } from './ModuleLessonModals';
import CommentItem from './CommentItem';
import NewCommentBox from './NewCommentBox';
import LessonCommentsPagination from './LessonCommentsPagination';

const COMMENTS_PER_PAGE = 20;

export function formatToBrasilia(dateString) {
  if (!dateString) return '';
  const isoString = dateString.endsWith('Z') || dateString.includes('+')
    ? dateString
    : `${dateString}Z`;

  const date = new Date(isoString);
  return new Intl.DateTimeFormat('pt-BR', {
    timeZone: 'America/Sao_Paulo',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  }).format(date);
}

export default function LessonComments({
  courseId,
  moduleId,
  lessonId,
  videoId = null,
  currentUser,
  isLightBg = false,
  targetCommentId = null
}) {
  const [comments, setComments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [newComment, setNewComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [commentToDelete, setCommentToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const [serverMeta, setServerMeta] = useState({ paginated: null, total: 0, totalPages: 1 });
  const serverPaginatedRef = useRef(null);
  const resolvedTargetRef = useRef(null);
  const skipNextFetchPageRef = useRef(null);

  const { addToast } = useToast();

  useEffect(() => {
    serverPaginatedRef.current = null;
    resolvedTargetRef.current = null;
    skipNextFetchPageRef.current = null;
    setServerMeta({ paginated: null, total: 0, totalPages: 1 });
    setCurrentPage(1);
  }, [courseId, moduleId, lessonId, videoId]);

  const fetchComments = useCallback(async (pageToFetch = currentPage) => {
    if (!courseId || !moduleId || !lessonId) return;
    setLoading(true);
    const token = localStorage.getItem('auth_token');
    const targetKey = targetCommentId ? `${lessonId}:${targetCommentId}` : null;
    const shouldResolveTarget = Boolean(targetKey && resolvedTargetRef.current !== targetKey);
    const params = new URLSearchParams({
      page: String(pageToFetch),
      limit: String(COMMENTS_PER_PAGE)
    });
    if (shouldResolveTarget) {
      params.set('target_comment_id', String(targetCommentId));
    }
    if (videoId) {
      params.set('video_id', String(videoId));
    }

    try {
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lessonId}/comments?${params.toString()}`,
        { headers: { Authorization: `Bearer ${token}` } }
      );
      if (res.ok) {
        const data = await res.json();
        if (data && Array.isArray(data.items)) {
          serverPaginatedRef.current = true;
          const totalCount = Number(data.total ?? data.items.length);
          const serverTotalPages = Math.max(1, Number(data.total_pages ?? 1));
          const resolvedPage = Number(data.page ?? pageToFetch);
          setServerMeta({ paginated: true, total: totalCount, totalPages: serverTotalPages });
          setComments(data.items);
          window.dispatchEvent(new CustomEvent('lesson-comments-count-updated', { detail: { lessonId, count: totalCount } }));
          if (shouldResolveTarget) {
            resolvedTargetRef.current = targetKey;
            if (resolvedPage !== pageToFetch) {
              skipNextFetchPageRef.current = resolvedPage;
              setCurrentPage(resolvedPage);
            }
          }
        } else {
          serverPaginatedRef.current = false;
          const loadedComments = Array.isArray(data) ? data : [];
          setServerMeta({
            paginated: false,
            total: loadedComments.length,
            totalPages: Math.max(1, Math.ceil(loadedComments.length / COMMENTS_PER_PAGE))
          });
          setComments(loadedComments);
          window.dispatchEvent(new CustomEvent('lesson-comments-count-updated', { detail: { lessonId, count: loadedComments.length } }));
        }
      } else {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao carregar comentários.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao buscar comentários.', 'error');
    } finally {
      setLoading(false);
    }
  }, [courseId, moduleId, lessonId, videoId, currentPage, targetCommentId, addToast]);

  useEffect(() => {
    if (serverPaginatedRef.current === false) return;
    if (skipNextFetchPageRef.current === currentPage) {
      skipNextFetchPageRef.current = null;
      return;
    }
    fetchComments(currentPage);
  }, [fetchComments, currentPage]);

  const isServerPaginated = serverMeta.paginated === true;
  const commentsList = Array.isArray(comments) ? comments : [];
  const totalCommentsCount = isServerPaginated ? serverMeta.total : commentsList.length;
  const totalPages = isServerPaginated
    ? serverMeta.totalPages
    : Math.max(1, Math.ceil(commentsList.length / COMMENTS_PER_PAGE));
  const startIndex = (currentPage - 1) * COMMENTS_PER_PAGE;
  const paginatedComments = isServerPaginated
    ? commentsList
    : commentsList.slice(startIndex, startIndex + COMMENTS_PER_PAGE);

  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, totalPages]);

  // Se houver um targetCommentId em modo legado, ajusta a página para onde o comentário está
  useEffect(() => {
    if (serverMeta.paginated !== false || !targetCommentId || commentsList.length === 0) return;
    const targetNum = Number(targetCommentId);
    const targetIdx = commentsList.findIndex(
      (c) => c.id === targetNum || (c.replies && c.replies.some((r) => r.id === targetNum))
    );
    if (targetIdx !== -1) {
      const targetPage = Math.floor(targetIdx / COMMENTS_PER_PAGE) + 1;
      if (currentPage !== targetPage) {
        setCurrentPage(targetPage);
      }
    }
  }, [serverMeta.paginated, targetCommentId, commentsList, currentPage]);

  // Scroll suave e destaque com efeito neon até o comentário favoritado
  useEffect(() => {
    if (!targetCommentId || loading || paginatedComments.length === 0) return;
    const timer = setTimeout(() => {
      const el =
        document.getElementById(`comment-item-${targetCommentId}`) ||
        document.getElementById(`comment-reply-${targetCommentId}`);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.classList.add('comment-highlight-pulse');
        setTimeout(() => {
          el.classList.remove('comment-highlight-pulse');
        }, 4000);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [targetCommentId, loading, paginatedComments]);

  const handleSendComment = async (e) => {
    e.preventDefault();
    if (!newComment.trim()) return;

    setSubmitting(true);
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lessonId}/comments`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`
          },
          body: JSON.stringify({ content: newComment.trim(), ...(videoId ? { video_id: videoId } : {}) })
        }
      );

      if (res.ok) {
        const created = await res.json();
        if (serverPaginatedRef.current === true) {
          const nextTotal = serverMeta.total + 1;
          const nextTotalPages = Math.max(1, Math.ceil(nextTotal / COMMENTS_PER_PAGE));
          setServerMeta({ paginated: true, total: nextTotal, totalPages: nextTotalPages });
          window.dispatchEvent(new CustomEvent('lesson-comments-count-updated', { detail: { lessonId, count: nextTotal } }));
          if (currentPage === nextTotalPages && comments.length < COMMENTS_PER_PAGE) {
            setComments((prev) => [...prev, { ...created, replies: created.replies || [] }]);
          } else if (currentPage !== nextTotalPages) {
            setCurrentPage(nextTotalPages);
          } else {
            await fetchComments(nextTotalPages);
          }
        } else {
          setComments((prev) => {
            const updated = [...prev, { ...created, replies: created.replies || [] }];
            const newTotalPages = Math.ceil(updated.length / COMMENTS_PER_PAGE);
            setCurrentPage(newTotalPages);
            window.dispatchEvent(new CustomEvent('lesson-comments-count-updated', { detail: { lessonId, count: updated.length } }));
            return updated;
          });
        }
        setNewComment('');
        addToast('Comentário publicado!', 'success');
        addToast('⚡ +5 XP ganhos! (Comentário na aula)', 'success');
        if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('app:check-level-up', { detail: { xpAlreadyToasted: 5 } }));
      } else {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao publicar comentário.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao enviar comentário.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSendReply = async (parentId, replyText) => {
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lessonId}/comments`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`
          },
          body: JSON.stringify({ content: replyText, parent_id: parentId, ...(videoId ? { video_id: videoId } : {}) })
        }
      );

      if (res.ok) {
        const createdReply = await res.json();
        setComments((prev) =>
          prev.map((c) => {
            if (c.id === parentId) {
              const existingReplies = c.replies || [];
              return { ...c, replies: [...existingReplies, createdReply] };
            }
            return c;
          })
        );
        addToast('Resposta publicada com sucesso!', 'success');
      } else {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao publicar resposta.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao enviar resposta.', 'error');
      throw err;
    }
  };

  const handleConfirmDelete = async () => {
    if (!commentToDelete) return;
    setDeleting(true);
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lessonId}/comments/${commentToDelete.id}`,
        {
          method: 'DELETE',
          headers: { Authorization: `Bearer ${token}` }
        }
      );

      if (res.ok) {
        const isRoot = comments.some((c) => c.id === commentToDelete.id);
        setCommentToDelete(null);
        if (isRoot && serverPaginatedRef.current === true) {
          const nextTotal = Math.max(0, serverMeta.total - 1);
          window.dispatchEvent(new CustomEvent('lesson-comments-count-updated', { detail: { lessonId, count: nextTotal } }));
          if (comments.length <= 1 && currentPage > 1) {
            setCurrentPage(currentPage - 1);
          } else {
            await fetchComments(currentPage);
          }
        } else {
          setComments((prev) => {
            if (isRoot) {
              const next = prev.filter((c) => c.id !== commentToDelete.id);
              window.dispatchEvent(new CustomEvent('lesson-comments-count-updated', { detail: { lessonId, count: next.length } }));
              return next;
            }
            return prev.map((c) => {
              if (c.replies && c.replies.some((r) => r.id === commentToDelete.id)) {
                return { ...c, replies: c.replies.filter((r) => r.id !== commentToDelete.id) };
              }
              return c;
            });
          });
        }
        addToast('Comentário excluído com sucesso.', 'success');
      } else {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao excluir comentário.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao excluir comentário.', 'error');
    } finally {
      setDeleting(false);
    }
  };

  const handleToggleLike = async (commentId) => {
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lessonId}/comments/${commentId}/like`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` }
        }
      );
      if (res.ok) {
        const data = await res.json();
        setComments((prev) =>
          prev.map((c) => {
            if (c.id === commentId) {
              return { ...c, likes_count: data.likes_count, liked_by_me: data.liked };
            }
            if (c.replies && c.replies.some((r) => r.id === commentId)) {
              return {
                ...c,
                replies: c.replies.map((r) =>
                  r.id === commentId
                    ? { ...r, likes_count: data.likes_count, liked_by_me: data.liked }
                    : r
                )
              };
            }
            return c;
          })
        );
      } else {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao curtir comentário.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao curtir comentário.', 'error');
    }
  };

  const canDeleteComment = (comment) => {
    if (!currentUser) return false;
    const isAuthor = comment.user_id === currentUser.id;
    const isManager = currentUser.role === 'superadmin' || currentUser.role === 'admin';
    return isAuthor || isManager;
  };

  const getRoleBadge = (role) => {
    if (role === 'superadmin') return { label: 'Super Admin', bg: '#fee2e2', text: '#ef4444' };
    if (role === 'admin') return { label: 'Admin', bg: '#fef3c7', text: '#d97706' };
    if (role === 'aluno') return { label: 'Aluno', bg: '#e0f2fe', text: '#0284c7' };
    return { label: role || 'Usuário', bg: '#f1f5f9', text: '#64748b' };
  };

    const textColor = isLightBg ? '#1e293b' : '#f8fafc';
    const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
    const formBg = isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.04)';
    const formBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.1)';
    const emptyBg = isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.02)';
    const emptyBorder = isLightBg ? '1px dashed #cbd5e1' : '1px dashed rgba(255, 255, 255, 0.12)';
    const paginationBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.04)';
    const paginationBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';

    return (
    <div style={{ marginTop: '16px' }} data-testid="lesson-comments-container">
      {/* Formulário de Envio de Novo Comentário */}
      <NewCommentBox
        currentUser={currentUser}
        newComment={newComment}
        setNewComment={setNewComment}
        onSubmit={handleSendComment}
        submitting={submitting}
        isLightBg={isLightBg}
        getRoleBadge={getRoleBadge}
      />

      {/* Lista de Comentários */}
      {loading ? (
        <div style={{ textAlign: 'center', padding: '24px', color: subTextColor, fontSize: '13px' }}>
          Carregando comentários...
        </div>
      ) : comments.length === 0 ? (
        <div style={{
          textAlign: 'center',
          padding: '40px 16px',
          backgroundColor: emptyBg,
          borderRadius: '8px',
          border: emptyBorder,
          color: subTextColor
        }}>
          <MessageSquare size={32} color={isLightBg ? '#94a3b8' : '#64748b'} style={{ margin: '0 auto 8px', opacity: 0.7 }} />
          <p style={{ fontSize: '13.5px', fontWeight: 600, color: textColor, margin: '0 0 4px 0' }}>
            Nenhum comentário ainda
          </p>
          <p style={{ fontSize: '12.5px', margin: 0 }}>
            Seja o primeiro a deixar uma dúvida ou comentário sobre esta aula!
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {paginatedComments.map((comment) => (
            <CommentItem
              key={comment.id}
              comment={comment}
              currentUser={currentUser}
              onReply={handleSendReply}
              onDeleteRequest={setCommentToDelete}
              onToggleLike={handleToggleLike}
              getRoleBadge={getRoleBadge}
              canDeleteComment={canDeleteComment}
              isLightBg={isLightBg}
            />
          ))}

          {/* Barra de Paginação (20 comentários por página) */}
          <LessonCommentsPagination
            currentPage={currentPage}
            totalPages={totalPages}
            startIndex={startIndex}
            pageSize={COMMENTS_PER_PAGE}
            totalCount={totalCommentsCount}
            onPrev={() => setCurrentPage((p) => Math.max(1, p - 1))}
            onNext={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
            isLightBg={isLightBg}
          />
        </div>
      )}

      {/* Modal de Confirmação de Exclusão do Comentário */}
      <ConfirmDeleteModal
        isOpen={!!commentToDelete}
        title="Excluir Comentário?"
        message="Tem certeza que deseja apagar este comentário? Esta ação não pode ser desfeita."
        loading={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setCommentToDelete(null)}
      />
    </div>
  );
}
