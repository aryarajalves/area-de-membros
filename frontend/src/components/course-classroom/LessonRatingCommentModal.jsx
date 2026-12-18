import React, { useState, useEffect } from 'react';
import { Star, X, MessageSquare, Loader2 } from 'lucide-react';

export default function LessonRatingCommentModal({
  isOpen,
  onClose,
  rating = 0,
  initialComment = '',
  saving = false,
  onSaveComment,
}) {
  const [selectedRating, setSelectedRating] = useState(rating || 0);
  const [hoverStar, setHoverStar] = useState(0);
  const [comment, setComment] = useState(initialComment || '');

  useEffect(() => {
    if (isOpen) {
      setSelectedRating(rating || 0);
      setHoverStar(0);
      setComment(initialComment || '');
    }
  }, [isOpen, rating, initialComment]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !saving) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, saving, onClose]);

  if (!isOpen) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!selectedRating) return;
    onSaveComment(comment, selectedRating);
  };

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
      data-testid="lesson-rating-comment-modal"
    >
      <div
        style={{
          backgroundColor: '#161b24',
          border: '1px solid rgba(255, 255, 255, 0.12)',
          borderRadius: '14px',
          width: '100%',
          maxWidth: '460px',
          padding: '20px',
          boxShadow: '0 24px 48px rgba(0, 0, 0, 0.6)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '12px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <MessageSquare size={18} color="#eab308" />
            <h3 style={{ margin: 0, fontSize: '15.5px', fontWeight: 700, color: '#f8fafc' }}>
              {selectedRating > 0
                ? `Avaliação (${selectedRating} ${selectedRating === 1 ? 'estrela' : 'estrelas'})`
                : 'Avaliar e Enviar Sugestão'}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            aria-label="Fechar"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              padding: '4px',
              lineHeight: 0,
            }}
          >
            <X size={18} />
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '12px' }}>
          {[1, 2, 3, 4, 5].map((s) => {
            const filled = (hoverStar || selectedRating) >= s;
            return (
              <button
                key={s}
                type="button"
                onClick={() => setSelectedRating(s)}
                onMouseEnter={() => setHoverStar(s)}
                onMouseLeave={() => setHoverStar(0)}
                data-testid={`modal-star-btn-${s}`}
                style={{ background: 'transparent', border: 'none', padding: '2px', cursor: 'pointer', lineHeight: 0 }}
              >
                <Star
                  size={20}
                  color={filled ? '#eab308' : '#475569'}
                  fill={filled ? '#eab308' : 'none'}
                />
              </button>
            );
          })}
          {selectedRating === 0 && (
            <span style={{ fontSize: '12px', color: '#facc15', marginLeft: '6px' }}>
              Escolha uma nota de 1 a 5
            </span>
          )}
        </div>

        <form onSubmit={handleSubmit} autoComplete="off">
          <label
            htmlFor="lesson-rating-comment-input"
            style={{ display: 'block', fontSize: '12.5px', color: '#cbd5e1', marginBottom: '6px' }}
          >
            Quer contar o que você mais gostou ou o que podemos melhorar? (opcional)
          </label>
          <textarea
            id="lesson-rating-comment-input"
            name="lesson_rating_comment_optional"
            autoComplete="off"
            rows={3}
            maxLength={1000}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Ex.: Explicação super clara, exemplo prático ajudou muito..."
            className="form-control-modern"
            style={{
              width: '100%',
              fontSize: '13px',
              padding: '10px 12px',
              resize: 'vertical',
              backgroundColor: 'rgba(15, 23, 42, 0.75)',
              color: '#f8fafc',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              borderRadius: '10px',
            }}
            data-testid="rating-comment-textarea"
          />
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '6px', marginBottom: '14px' }}>
            <span style={{ fontSize: '11px', color: '#64748b' }}>
              {comment.length}/1000 caracteres
            </span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={onClose}
              disabled={saving}
              data-testid="skip-rating-comment-btn"
            >
              Pular
            </button>
            <button
              type="submit"
              className="primary-btn"
              disabled={saving || selectedRating === 0}
              data-testid="save-rating-comment-btn"
              style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}
            >
              {saving ? <Loader2 size={14} className="spin" /> : null}
              <span>{saving ? 'Salvando...' : 'Salvar Comentário'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
