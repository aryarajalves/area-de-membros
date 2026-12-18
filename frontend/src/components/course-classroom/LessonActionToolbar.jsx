import React, { useState, useEffect } from 'react';
import { CheckCircle2, Star, Flag, Loader2, Bookmark } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import LessonRatingsModal from './LessonRatingsModal';
import LessonRatingCommentModal from './LessonRatingCommentModal';
import LessonReportModal from './LessonReportModal';

export default function LessonActionToolbar({
  courseId,
  lessonId,
  isCompleted = false,
  onToggleComplete,
  currentUser,
  activeVideoId = null,
  activePartNumber = 1,
  totalPartsCount = 1,
  isCurrentPartCompleted = false,
  hasNextPart = false,
  onAdvanceToNextPart = null
}) {
  const { addToast } = useToast();
  const [ratingData, setRatingData] = useState({ user_rating: 0, user_comment: '', average_rating: 0, total_ratings: 0 });
  const [hoverRating, setHoverRating] = useState(0);
  const [savingRating, setSavingRating] = useState(false);
  const [showRatingCommentModal, setShowRatingCommentModal] = useState(false);
  const [savingRatingComment, setSavingRatingComment] = useState(false);
  const [showReportModal, setShowReportModal] = useState(false);
  const [reportIssueType, setReportIssueType] = useState('video');
  const [reportDescription, setReportDescription] = useState('');
  const [sendingReport, setSendingReport] = useState(false);
  const [togglingProgress, setTogglingProgress] = useState(false);
  const [isLessonFavorited, setIsLessonFavorited] = useState(false);
  const [togglingFavorite, setTogglingFavorite] = useState(false);
  const [showRatingsModal, setShowRatingsModal] = useState(false);
  const isManager = currentUser?.role === 'superadmin' || currentUser?.role === 'admin';

  // Busca status de favorito da aula
  useEffect(() => {
    if (!lessonId) return;
    const fetchFavoriteStatus = async () => {
      try {
        const token = localStorage.getItem('auth_token');
        const res = await fetch(`/api/v1/favorites/lessons/${lessonId}/status`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {}
        });
        if (res.ok) {
          const data = await res.json();
          setIsLessonFavorited(!!data.is_favorited);
        }
      } catch (err) {
        console.error('Erro ao verificar favorito da aula:', err);
      }
    };
    fetchFavoriteStatus();
  }, [lessonId]);

  const handleToggleFavoriteLesson = async () => {
    if (togglingFavorite || !lessonId) return;
    setTogglingFavorite(true);
    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch(`/api/v1/favorites/lessons/${lessonId}/toggle`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      if (res.ok) {
        const data = await res.json();
        const favState = data.is_favorited !== undefined ? data.is_favorited : data.is_favorite;
        setIsLessonFavorited(!!favState);
        addToast(
          favState ? 'Aula adicionada aos favoritos!' : 'Aula removida dos favoritos.',
          'success'
        );
        window.dispatchEvent(new CustomEvent('favorites_updated'));
      }
    } catch (err) {
      console.error('Erro ao alternar favorito da aula:', err);
      addToast('Erro ao atualizar favorito da aula.', 'error');
    } finally {
      setTogglingFavorite(false);
    }
  };

  // Busca avaliação da aula
  useEffect(() => {
    if (!courseId || !lessonId) return;

    const fetchRating = async () => {
      try {
        const token = localStorage.getItem('auth_token');
        const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/rating`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {}
        });
        if (res.ok) {
          const data = await res.json();
          setRatingData(data);
        }
      } catch (err) {
        console.error('Erro ao buscar avaliação da aula:', err);
      }
    };

    fetchRating();
  }, [courseId, lessonId]);

  const isMultiPart = totalPartsCount > 1 && Boolean(activeVideoId);

  // Alterna status de aula (ou parte individual) assistida
  const handleToggleComplete = async () => {
    if (togglingProgress) return;
    setTogglingProgress(true);
    try {
      const nextStatus = isMultiPart ? !isCurrentPartCompleted : !isCompleted;
      const token = localStorage.getItem('auth_token');
      const bodyPayload = isMultiPart
        ? { is_completed: nextStatus, video_id: activeVideoId }
        : { is_completed: nextStatus };
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/progress`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: JSON.stringify(bodyPayload)
      });

      if (res.ok) {
        const data = typeof res.json === 'function' ? await res.json().catch(() => ({})) : {};
        const finalLessonCompleted = isMultiPart ? Boolean(data?.is_completed) : nextStatus;
        if (onToggleComplete) {
          if (isMultiPart) {
            onToggleComplete(lessonId, finalLessonCompleted, {
              completedVideoIds: data?.completed_video_ids || [],
              stayInLesson: !finalLessonCompleted
            });
          } else {
            onToggleComplete(lessonId, finalLessonCompleted);
          }
        }
        if (isMultiPart && nextStatus && !finalLessonCompleted) {
          const pct = data?.lesson_progress_pct ?? Math.round((activePartNumber / totalPartsCount) * 100);
          addToast(
            `Parte ${activePartNumber} de ${totalPartsCount} concluída (${pct}%)!${hasNextPart ? ` Carregando Parte ${activePartNumber + 1}...` : ''}`,
            'success'
          );
          if (hasNextPart) onAdvanceToNextPart?.();
        } else if (finalLessonCompleted) {
          const xp = data?.xp_awarded !== undefined ? Number(data.xp_awarded) : 15;
          const modXp = Number(data?.module_xp_awarded || 0);
          const courseXp = Number(data?.course_xp_awarded || 0);
          if (xp > 0) addToast(`⚡ +${xp} XP ganhos! (Conclusão de aula)`, 'success');
          if (modXp > 0) addToast(`🏆 +${modXp} XP de Bônus! (Módulo concluído!)`, 'success', 4500);
          if (courseXp > 0) addToast(`👑 +${courseXp} XP de Bônus! (Curso 100% concluído!)`, 'success', 5500);
          if (typeof window !== 'undefined') {
            window.dispatchEvent(new CustomEvent('app:check-level-up', { detail: { xpAlreadyToasted: xp + modXp + courseXp } }));
          }
          addToast('Aula marcada como concluída! Parabéns!', 'success');
        } else {
          addToast(isMultiPart ? `Parte ${activePartNumber} desmarcada.` : 'Aula marcada como não assistida.', 'success');
        }
      } else {
        addToast('Não foi possível atualizar o progresso da aula.', 'error');
      }
    } catch (err) {
      console.error('Erro ao alternar progresso:', err);
      addToast('Erro ao atualizar o progresso.', 'error');
    } finally {
      setTogglingProgress(false);
    }
  };

  // Salva avaliação por estrelas
  const handleRate = async (stars) => {
    if (savingRating) return;
    const newRating = ratingData.user_rating === stars ? 0 : stars;
    setSavingRating(true);

    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/rating`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({ rating: newRating })
      });

      if (res.ok) {
        const data = await res.json();
        setRatingData(data);
        addToast(
          newRating > 0 ? `Avaliação de ${newRating} estrelas registrada!` : 'Avaliação removida.',
          'success'
        );
        if (newRating > 0) {
          setShowRatingCommentModal(true);
        }
      } else {
        addToast('Erro ao salvar avaliação.', 'error');
      }
    } catch (err) {
      console.error('Erro ao avaliar aula:', err);
      addToast('Erro de conexão ao avaliar.', 'error');
    } finally {
      setSavingRating(false);
    }
  };

  // Salva comentário opcional vinculado à avaliação em estrelas
  const handleSaveRatingComment = async (commentText, chosenRating) => {
    const finalRating = chosenRating || ratingData.user_rating;
    if (savingRatingComment || !finalRating) return;
    setSavingRatingComment(true);
    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/rating`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          rating: finalRating,
          comment: commentText,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setRatingData(data);
        setShowRatingCommentModal(false);
        addToast('Sugestão / avaliação salva com sucesso!', 'success');
      } else {
        addToast('Erro ao salvar comentário da avaliação.', 'error');
      }
    } catch (err) {
      console.error('Erro ao salvar comentário da avaliação:', err);
      addToast('Erro de conexão ao salvar comentário.', 'error');
    } finally {
      setSavingRatingComment(false);
    }
  };

  // Envia reporte de problema
  const handleSendReport = async (e) => {
    e.preventDefault();
    if (!reportDescription.trim()) {
      addToast('Por favor, descreva o problema encontrado.', 'error');
      return;
    }

    setSendingReport(true);
    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch(`/api/v1/courses/${courseId}/lessons/${lessonId}/reports`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          issue_type: reportIssueType,
          description: reportDescription.trim()
        })
      });

      if (res.ok) {
        addToast('Problema reportado com sucesso! A equipe irá analisar.', 'success');
        setShowReportModal(false);
        setReportDescription('');
      } else {
        const errorData = await res.json().catch(() => ({}));
        addToast(errorData.detail || 'Erro ao enviar relato.', 'error');
      }
    } catch (err) {
      console.error('Erro ao reportar problema:', err);
      addToast('Erro de conexão ao enviar relato.', 'error');
    } finally {
      setSendingReport(false);
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '14px',
        padding: '18px 0',
        backgroundColor: 'transparent',
        borderTop: '1px dashed rgba(148, 163, 184, 0.2)',
        borderBottom: '1px solid rgba(148, 163, 184, 0.12)',
        marginTop: '24px',
        marginBottom: '20px'
      }}
      data-testid="lesson-action-toolbar"
    >
      {/* 1. Avaliação de 0 a 5 Estrelas */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '3px',
            backgroundColor: 'rgba(255, 255, 255, 0.05)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
            borderRadius: '999px',
            padding: '5px 12px'
          }}
          data-testid="star-rating-container"
        >
          {[1, 2, 3, 4, 5].map((star) => {
            const isFilled = (hoverRating || ratingData.user_rating) >= star;
            return (
              <button
                key={star}
                type="button"
                onClick={() => handleRate(star)}
                onMouseEnter={() => setHoverRating(star)}
                onMouseLeave={() => setHoverRating(0)}
                disabled={savingRating}
                title={`Avaliar com ${star} estrela${star > 1 ? 's' : ''}`}
                style={{
                  background: 'transparent',
                  border: 'none',
                  padding: '2px',
                  cursor: 'pointer',
                  lineHeight: 0
                }}
                data-testid={`star-btn-${star}`}
              >
                <Star
                  size={17}
                  color={isFilled ? '#eab308' : '#64748b'}
                  fill={isFilled ? '#eab308' : 'none'}
                  style={{ transition: 'all 0.1s ease' }}
                />
              </button>
            );
          })}
        </div>

        {ratingData.total_ratings > 0 ? (
          isManager ? (
            <button
              type="button"
              onClick={() => setShowRatingsModal(true)}
              title="Ver quem avaliou esta aula"
              data-testid="lesson-rating-stats"
              style={{
                background: 'rgba(255, 255, 255, 0.05)',
                border: '1px solid rgba(255, 255, 255, 0.12)',
                borderRadius: '999px',
                padding: '4px 10px',
                fontSize: '12px',
                color: '#cbd5e1',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              {ratingData.average_rating} ({ratingData.total_ratings} {ratingData.total_ratings === 1 ? 'avaliação' : 'avaliações'})
            </button>
          ) : (
            <span style={{ fontSize: '12px', color: '#94a3b8', fontWeight: 500 }} data-testid="lesson-rating-stats">
              {ratingData.average_rating} ({ratingData.total_ratings} {ratingData.total_ratings === 1 ? 'avaliação' : 'avaliações'})
            </span>
          )
        ) : (
          <span style={{ fontSize: '12px', color: '#64748b' }}>
            Avaliar aula
          </span>
        )}
        <button
          type="button"
          onClick={() => setShowRatingCommentModal(true)}
          data-testid="edit-rating-comment-btn"
          style={{
            background: 'rgba(234, 179, 8, 0.14)',
            border: '1px solid rgba(234, 179, 8, 0.35)',
            borderRadius: '999px',
            padding: '5px 12px',
            fontSize: '12px',
            fontWeight: 600,
            color: '#facc15',
            cursor: 'pointer',
          }}
        >
          {ratingData.user_comment ? 'Editar sugestão' : 'Enviar Sugestão'}
        </button>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
        {/* Botão de Favoritar Aula */}
        <button
          type="button"
          onClick={handleToggleFavoriteLesson}
          disabled={togglingFavorite}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            padding: '8px 14px',
            borderRadius: '999px',
            fontSize: '12.5px',
            fontWeight: 600,
            color: isLessonFavorited ? '#38bdf8' : '#94a3b8',
            backgroundColor: isLessonFavorited ? 'rgba(56, 189, 248, 0.16)' : 'rgba(255, 255, 255, 0.05)',
            border: isLessonFavorited ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.12)',
            cursor: togglingFavorite ? 'wait' : 'pointer',
            transition: 'all 0.15s ease'
          }}
          data-testid="toggle-lesson-favorite-btn"
          title={isLessonFavorited ? 'Remover dos favoritos' : 'Favoritar aula'}
        >
          <Bookmark size={14} fill={isLessonFavorited ? '#38bdf8' : 'none'} color="#38bdf8" />
          <span>{isLessonFavorited ? 'Favoritada' : 'Favoritar'}</span>
        </button>

        {/* 2. Botão de Relatar Problema */}
        <button
          type="button"
          onClick={() => setShowReportModal(true)}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '6px',
            padding: '8px 14px',
            borderRadius: '999px',
            fontSize: '12.5px',
            fontWeight: 600,
            color: '#94a3b8',
            backgroundColor: 'rgba(255, 255, 255, 0.05)',
            border: '1px solid rgba(255, 255, 255, 0.12)',
            cursor: 'pointer'
          }}
          data-testid="open-report-issue-btn"
          title="Relatar algum problema nesta aula"
        >
          <Flag size={13} color="#ef4444" />
          <span>Relatar Problema</span>
        </button>

        {/* 3. Botão de Conclusão da Aula ou da Parte Ativa */}
        {(() => {
          const activeChecked = isMultiPart ? isCurrentPartCompleted : isCompleted;
          const completeBtnLabel = isMultiPart
            ? (isCurrentPartCompleted
              ? `Parte ${activePartNumber}/${totalPartsCount} Concluída`
              : (hasNextPart ? `Concluir Parte ${activePartNumber} e ir para Parte ${activePartNumber + 1}` : `Concluir Parte ${activePartNumber} e Finalizar Aula`))
            : (isCompleted ? 'Aula Concluída' : 'Marcar como Assistida');
          return (
            <button
              type="button"
              onClick={handleToggleComplete}
              disabled={togglingProgress}
              style={{
                display: 'inline-flex', alignItems: 'center', gap: '8px', padding: '8px 18px', borderRadius: '999px',
                fontSize: '13px', fontWeight: 600, cursor: togglingProgress ? 'wait' : 'pointer',
                border: activeChecked ? '1px solid rgba(34, 197, 94, 0.6)' : '1px solid rgba(34, 197, 94, 0.4)',
                backgroundColor: activeChecked ? 'rgba(34, 197, 94, 0.22)' : 'rgba(34, 197, 94, 0.14)',
                color: '#4ade80', transition: 'all 0.15s ease'
              }}
              data-testid="toggle-lesson-complete-btn"
            >
              <span>{completeBtnLabel}</span>
              <CheckCircle2 size={15} color="#4ade80" style={{ transition: 'color 0.15s ease' }} />
            </button>
          );
        })()}
      </div>

      <LessonReportModal
        isOpen={showReportModal}
        onClose={() => setShowReportModal(false)}
        reportIssueType={reportIssueType}
        setReportIssueType={setReportIssueType}
        reportDescription={reportDescription}
        setReportDescription={setReportDescription}
        sendingReport={sendingReport}
        onSubmit={handleSendReport}
      />
      <LessonRatingsModal
        isOpen={showRatingsModal}
        onClose={() => setShowRatingsModal(false)}
        courseId={courseId}
        lessonId={lessonId}
      />
      <LessonRatingCommentModal
        isOpen={showRatingCommentModal}
        onClose={() => setShowRatingCommentModal(false)}
        rating={ratingData.user_rating}
        initialComment={ratingData.user_comment || ''}
        saving={savingRatingComment}
        onSaveComment={handleSaveRatingComment}
      />
    </div>
  );
}
