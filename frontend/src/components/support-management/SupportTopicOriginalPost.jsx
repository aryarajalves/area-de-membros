import React, { useState } from 'react';
import { Heart, MessageSquare, CheckCircle2, HelpCircle, Star, ZoomIn, Layers, PlayCircle, ExternalLink, Pencil, Check, X, Loader2 } from 'lucide-react';
import { getInitials, formatTimeAgo } from './SupportTopicCard';

export default function SupportTopicOriginalPost({
  topic,
  currentUser,
  onToggleLike,
  onToggleStatus,
  onMarkResolving,
  onEditTopic,
  onImageClick,
  onCloseModal,
}) {
  const [isEditing, setIsEditing] = useState(false);
  const [editTitle, setEditTitle] = useState('');
  const [editContent, setEditContent] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  if (!topic) return null;

  const isAuthor = currentUser?.id === topic.author.id;
  const isManager = ['superadmin', 'admin'].includes(currentUser?.role);
  const canManageStatus = isAuthor || isManager;
  const isResolved = topic.status === 'resolved';

  const handleOpenEdit = () => {
    setEditTitle(topic.title || '');
    setEditContent(topic.content || '');
    setIsEditing(true);
  };
  const handleSaveEdit = async () => {
    if (!onEditTopic || editTitle.trim().length < 3 || editContent.trim().length < 5) return;
    setSavingEdit(true);
    try {
      const ok = await onEditTopic(topic.id, { title: editTitle.trim(), content: editContent.trim() });
      if (ok !== false) setIsEditing(false);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleGoToModuleOrLesson = () => {
    const courseId = topic.course?.id || topic.course_id;
    if (!courseId) return;
    if (onCloseModal) onCloseModal();
    window.dispatchEvent(new CustomEvent('app:navigate_tab', { detail: { tab: 'courses' } }));
    const dispatchOpen = () => {
      window.dispatchEvent(
        new CustomEvent('open_course_lesson', {
          detail: {
            courseId: Number(courseId),
            moduleId: topic.module_id ? Number(topic.module_id) : null,
            lessonId: topic.lesson_id ? Number(topic.lesson_id) : null,
          },
        })
      );
    };
    setTimeout(dispatchOpen, 150);
  };

  return (
    <div
      style={{
        backgroundColor: 'rgba(30, 41, 59, 0.4)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
        borderRadius: '12px',
        padding: 'clamp(14px, 3vw, 20px)',
      }}
      data-testid="support-topic-original-post"
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '14px', flexWrap: 'wrap', gap: '10px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 }}>
          <div
            data-testid="original-post-avatar"
            style={{
              width: '44px',
              height: '44px',
              borderRadius: '50%',
              backgroundColor: isResolved ? '#10b981' : '#0284c7',
              color: '#fff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 700,
              fontSize: '15px',
              flexShrink: 0,
            }}
          >
            {getInitials(topic.author.name)}
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
              <span style={{ fontSize: '15px', fontWeight: 600, color: '#f8fafc' }}>
                {topic.author.name}
              </span>
              {['admin', 'superadmin'].includes(topic.author.role) && (
                <span
                  style={{
                    fontSize: '10px',
                    fontWeight: 700,
                    padding: '1px 6px',
                    borderRadius: '4px',
                    backgroundColor: 'rgba(56, 189, 248, 0.15)',
                    color: '#38bdf8',
                    border: '1px solid rgba(56, 189, 248, 0.3)',
                  }}
                >
                  Instrutor
                </span>
              )}
              {isResolved && (
                <span
                  style={{
                    fontSize: '10px',
                    fontWeight: 700,
                    padding: '2px 7px',
                    borderRadius: '4px',
                    backgroundColor: 'rgba(16, 185, 129, 0.18)',
                    color: '#34d399',
                    border: '1px solid rgba(16, 185, 129, 0.35)',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                  data-testid="detail-resolved-badge"
                >
                  <CheckCircle2 size={11} />
                  Resolvida
                </span>
              )}
            </div>
            <span style={{ fontSize: '12px', color: '#64748b' }}>
              {formatTimeAgo(topic.created_at)}
            </span>
          </div>
        </div>

        {/* Botão de Alternar Status (Resolvida / Resolvendo / Em Aberto) */}
        {canManageStatus && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            {onEditTopic && !isEditing && (
              <button
                type="button"
                onClick={handleOpenEdit}
                data-testid="edit-topic-btn"
                style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', padding: '6px 11px', borderRadius: '8px', fontSize: '12px', fontWeight: 600, backgroundColor: 'rgba(56, 189, 248, 0.14)', color: '#38bdf8', border: '1px solid rgba(56, 189, 248, 0.35)', cursor: 'pointer' }}
                title="Editar pergunta"
              >
                <Pencil size={12} /> <span>Editar</span>
              </button>
            )}
            {!isResolved && topic.status !== 'resolving' && onMarkResolving && (
              <button
                type="button"
                onClick={onMarkResolving}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '6px 12px',
                  borderRadius: '8px',
                  fontSize: '12px',
                  fontWeight: 600,
                  backgroundColor: 'rgba(245, 158, 11, 0.15)',
                  color: '#fbbf24',
                  border: '1px solid rgba(245, 158, 11, 0.35)',
                  cursor: 'pointer',
                }}
                data-testid="mark-topic-resolving-btn"
              >
                <span>Resolvendo</span>
              </button>
            )}
            <button
              type="button"
              onClick={onToggleStatus}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 600,
                backgroundColor: isResolved ? 'rgba(16, 185, 129, 0.15)' : 'rgba(245, 158, 11, 0.15)',
                color: isResolved ? '#34d399' : '#fbbf24',
                border: `1px solid ${isResolved ? 'rgba(16, 185, 129, 0.35)' : 'rgba(245, 158, 11, 0.35)'}`,
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
              data-testid="toggle-topic-status-btn"
              title={isResolved ? 'Clique para reabrir esta dúvida' : 'Clique para marcar como dúvida resolvida'}
            >
              <CheckCircle2 size={13} />
              <span>{isResolved ? '✓ Resolvida (Reabrir)' : topic.status === 'resolving' ? 'Resolvendo (Concluir)' : 'Marcar como Resolvida'}</span>
            </button>
          </div>
        )}
      </div>

      {isEditing ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginBottom: '16px' }} data-testid="edit-topic-form">
          <input
            type="text"
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            autoComplete="off"
            placeholder="Título da dúvida"
            data-testid="edit-topic-title-input"
            style={{ width: '100%', padding: '9px 12px', borderRadius: '8px', border: '1px solid rgba(56, 189, 248, 0.45)', backgroundColor: 'rgba(15, 23, 42, 0.9)', color: '#f8fafc', fontSize: '15px', fontWeight: 600, outline: 'none' }}
          />
          <textarea
            value={editContent}
            onChange={(e) => setEditContent(e.target.value)}
            rows={4}
            autoComplete="off"
            placeholder="Descreva sua dúvida"
            data-testid="edit-topic-content-input"
            style={{ width: '100%', padding: '9px 12px', borderRadius: '8px', border: '1px solid rgba(56, 189, 248, 0.45)', backgroundColor: 'rgba(15, 23, 42, 0.9)', color: '#f8fafc', fontSize: '14px', resize: 'vertical', outline: 'none' }}
          />
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '8px' }}>
            <button type="button" disabled={savingEdit} onClick={() => setIsEditing(false)} style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '6px 12px', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.15)', background: 'transparent', color: '#cbd5e1', fontSize: '12px', cursor: 'pointer' }}>
              <X size={13} /> Cancelar
            </button>
            <button type="button" disabled={savingEdit || editTitle.trim().length < 3 || editContent.trim().length < 5} onClick={handleSaveEdit} data-testid="save-topic-edit-btn" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '6px 14px', borderRadius: '8px', border: 'none', background: '#0284c7', color: '#fff', fontSize: '12px', fontWeight: 600, cursor: savingEdit ? 'wait' : 'pointer' }}>
              {savingEdit ? <Loader2 size={13} className="spin-animation" /> : <Check size={13} />} Salvar alterações
            </button>
          </div>
        </div>
      ) : (
        <>
          <h1 style={{ fontSize: '18px', fontWeight: 700, color: '#f8fafc', margin: '0 0 10px 0' }}>
            {topic.title}
          </h1>
          <p style={{ fontSize: '14px', color: '#cbd5e1', lineHeight: '1.6', margin: '0 0 16px 0', whiteSpace: 'pre-wrap' }}>
            {topic.content}
          </p>
        </>
      )}

      {(topic.module_title || topic.lesson_title) && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            flexWrap: 'wrap',
            marginBottom: '12px',
          }}
          data-testid="topic-context-badges"
        >
          {topic.module_title && (
            <button
              type="button"
              onClick={handleGoToModuleOrLesson}
              title="Clique para abrir este módulo/aula no curso"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                fontSize: '12px',
                fontWeight: 600,
                padding: '6px 11px',
                borderRadius: '8px',
                backgroundColor: 'rgba(139, 92, 246, 0.16)',
                color: '#c4b5fd',
                border: '1px solid rgba(139, 92, 246, 0.4)',
                cursor: 'pointer',
                textAlign: 'left',
                transition: 'all 0.15s ease',
              }}
              data-testid="detail-module-badge"
            >
              <Layers size={13} style={{ flexShrink: 0 }} />
              <span>Módulo: {topic.module_title}</span>
              <ExternalLink size={12} style={{ flexShrink: 0, opacity: 0.8 }} />
            </button>
          )}
          {topic.lesson_title && (
            <button
              type="button"
              onClick={handleGoToModuleOrLesson}
              title="Clique para ir direto para esta aula"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                fontSize: '12px',
                fontWeight: 600,
                padding: '6px 11px',
                borderRadius: '8px',
                backgroundColor: 'rgba(56, 189, 248, 0.16)',
                color: '#7dd3fc',
                border: '1px solid rgba(56, 189, 248, 0.4)',
                cursor: 'pointer',
                textAlign: 'left',
                transition: 'all 0.15s ease',
              }}
              data-testid="detail-lesson-badge"
            >
              <PlayCircle size={13} style={{ flexShrink: 0 }} />
              <span>Aula: {topic.lesson_title}</span>
              <ExternalLink size={12} style={{ flexShrink: 0, opacity: 0.8 }} />
            </button>
          )}
        </div>
      )}



      {/* Galeria de Imagens anexas com clique para Lightbox */}
      {(() => {
        const allImages =
          Array.isArray(topic.image_urls) && topic.image_urls.length > 0
            ? topic.image_urls
            : topic.image_url
              ? [topic.image_url]
              : [];
        if (allImages.length === 0) return null;
        return (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: allImages.length > 1 ? 'repeat(auto-fill, minmax(220px, 1fr))' : '1fr',
              gap: '12px',
              marginBottom: '16px',
            }}
            data-testid="topic-attached-images-gallery"
          >
            {allImages.map((imgUrl, idx) => (
              <div
                key={`${imgUrl}-${idx}`}
                style={{
                  borderRadius: '10px',
                  overflow: 'hidden',
                  border: '1px solid rgba(255, 255, 255, 0.1)',
                  position: 'relative',
                  cursor: 'pointer',
                  display: 'inline-block',
                  maxWidth: '100%',
                  backgroundColor: '#020617',
                }}
                onClick={() => onImageClick && onImageClick(imgUrl, topic.title)}
                title="Clique para ver a imagem em tela cheia"
                data-testid={idx === 0 ? 'topic-attached-image' : `topic-attached-image-${idx}`}
              >
                <img
                  src={imgUrl}
                  alt={`Imagem ${idx + 1} da dúvida`}
                  style={{
                    width: '100%',
                    maxHeight: allImages.length > 1 ? '220px' : '360px',
                    objectFit: 'contain',
                    backgroundColor: '#020617',
                    display: 'block',
                  }}
                />
                <div
                  style={{
                    position: 'absolute',
                    bottom: '8px',
                    right: '8px',
                    backgroundColor: 'rgba(0,0,0,0.65)',
                    color: '#fff',
                    padding: '4px 8px',
                    borderRadius: '6px',
                    fontSize: '11px',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                >
                  <ZoomIn size={13} /> Clique para ampliar
                </div>
              </div>
            ))}
          </div>
        );
      })()}

      {/* Barra de Ações do Tópico */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '16px', paddingTop: '12px', borderTop: '1px solid rgba(255, 255, 255, 0.06)' }}>
        <button
          type="button"
          onClick={onToggleLike}
          style={{
            background: 'transparent',
            border: 'none',
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
            color: topic.liked_by_me ? '#ef4444' : '#94a3b8',
            cursor: 'pointer',
            fontSize: '13px',
            fontWeight: 600,
            padding: '6px 10px',
            borderRadius: '8px',
            transition: 'all 0.15s ease',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.color = '#ef4444';
            e.currentTarget.style.backgroundColor = 'rgba(239, 68, 68, 0.1)';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.color = topic.liked_by_me ? '#ef4444' : '#94a3b8';
            e.currentTarget.style.backgroundColor = 'transparent';
          }}
          data-testid="detail-like-btn"
        >
          <Heart size={18} fill={topic.liked_by_me ? '#ef4444' : 'none'} color={topic.liked_by_me ? '#ef4444' : '#94a3b8'} />
          <span>{topic.likes_count || 0} curtidas</span>
        </button>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: '#94a3b8', fontSize: '13px', fontWeight: 600 }}>
          <MessageSquare size={18} />
          <span>{topic.replies?.length || 0} respostas</span>
        </div>
      </div>
    </div>
  );
}
