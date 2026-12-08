import React, { useState, useEffect } from 'react';
import { Clock, Pencil, Loader2, Database, X } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

export default function KnowledgeQaChunkCard({
  chunk,
  index,
  isLightBg = false,
  onChunkUpdated
}) {
  const { addToast } = useToast();
  const [isEditing, setIsEditing] = useState(false);
  const [question, setQuestion] = useState(chunk.question_text || '');
  const [answer, setAnswer] = useState(chunk.answer_text || '');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setQuestion(chunk.question_text || '');
    setAnswer(chunk.answer_text || '');
  }, [chunk.question_text, chunk.answer_text]);

  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const borderColor = isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.1)';
  const inputBg = isLightBg ? '#ffffff' : 'rgba(15, 23, 42, 0.75)';
  const inputBorder = isLightBg ? '#cbd5e1' : 'rgba(148, 163, 184, 0.28)';

  const handleOpenEdit = () => {
    setQuestion(chunk.question_text || '');
    setAnswer(chunk.answer_text || '');
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    if (saving) return;
    setQuestion(chunk.question_text || '');
    setAnswer(chunk.answer_text || '');
    setIsEditing(false);
  };

  const handleSaveAndReembed = async () => {
    const cleanQ = question.trim();
    const cleanA = answer.trim();

    if (cleanQ.length < 3 || cleanA.length < 3) {
      addToast('Pergunta e resposta devem ter pelo menos 3 caracteres.', 'error');
      return;
    }

    try {
      setSaving(true);
      const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
      const res = await fetch(`/api/v1/tutor-ia/knowledge-base/chunks/${chunk.id}/qa`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        },
        body: JSON.stringify({
          question_text: cleanQ,
          answer_text: cleanA
        })
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Erro ao atualizar e re-enviar ao banco vetorial.');
      }

      if (data.chunk) {
        onChunkUpdated?.(data.chunk);
      }
      setIsEditing(false);
      addToast(
        data.message || 'Pergunta e resposta atualizadas e enviadas ao banco vetorial!',
        'success'
      );
    } catch (err) {
      addToast(err.message || 'Falha ao enviar alteração para o banco vetorial.', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      data-testid={`chunk-item-${index}`}
      style={{
        padding: '14px 16px',
        borderRadius: '10px',
        backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.03)',
        border: isEditing ? '1px solid rgba(168, 85, 247, 0.55)' : `1px solid ${borderColor}`,
        display: 'flex',
        flexDirection: 'column',
        gap: '10px',
        transition: 'border-color 0.2s ease'
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '11.5px', gap: '8px', flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span
            style={{
              backgroundColor: '#7c3aed',
              color: '#fff',
              fontWeight: 700,
              padding: '2px 8px',
              borderRadius: '6px'
            }}
          >
            Q&A #{index + 1}
          </span>
          <span style={{ color: subTextColor, display: 'flex', alignItems: 'center', gap: '4px' }}>
            <Clock size={12} />
            {chunk.start_time_str} até {chunk.end_time_str}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ color: subTextColor }}>
            ~{chunk.token_count} palavras/tokens
          </span>
          {!isEditing && (
            <button
              type="button"
              onClick={handleOpenEdit}
              data-testid={`btn-edit-qa-${chunk.id}`}
              title="Editar pergunta e resposta e re-enviar ao banco vetorial"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                padding: '4px 10px',
                borderRadius: '6px',
                backgroundColor: 'rgba(13, 148, 136, 0.14)',
                border: '1px solid rgba(13, 148, 136, 0.35)',
                color: isLightBg ? '#0f766e' : '#2dd4bf',
                fontSize: '11.5px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              <Pencil size={11} />
              <span>Editar</span>
            </button>
          )}
        </div>
      </div>

      {isEditing ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <label
              htmlFor={`qa-question-${chunk.id}`}
              style={{ fontSize: '11.5px', fontWeight: 600, color: subTextColor }}
            >
              Pergunta
            </label>
            <textarea
              id={`qa-question-${chunk.id}`}
              data-testid={`input-edit-qa-question-${chunk.id}`}
              value={question}
              disabled={saving}
              maxLength={1000}
              rows={2}
              onChange={(e) => setQuestion(e.target.value)}
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '9px 11px',
                borderRadius: '8px',
                border: `1px solid ${inputBorder}`,
                backgroundColor: inputBg,
                color: textColor,
                fontSize: '13px',
                fontWeight: 600,
                fontFamily: 'inherit',
                resize: 'vertical',
                outline: 'none'
              }}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <label
              htmlFor={`qa-answer-${chunk.id}`}
              style={{ fontSize: '11.5px', fontWeight: 600, color: subTextColor }}
            >
              Resposta
            </label>
            <textarea
              id={`qa-answer-${chunk.id}`}
              data-testid={`input-edit-qa-answer-${chunk.id}`}
              value={answer}
              disabled={saving}
              maxLength={6000}
              rows={4}
              onChange={(e) => setAnswer(e.target.value)}
              style={{
                width: '100%',
                boxSizing: 'border-box',
                padding: '9px 11px',
                borderRadius: '8px',
                border: `1px solid ${inputBorder}`,
                backgroundColor: inputBg,
                color: textColor,
                fontSize: '12.5px',
                lineHeight: 1.5,
                fontFamily: 'inherit',
                resize: 'vertical',
                outline: 'none'
              }}
            />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '8px', flexWrap: 'wrap' }}>
            <button
              type="button"
              disabled={saving}
              onClick={handleCancelEdit}
              data-testid={`btn-cancel-edit-qa-${chunk.id}`}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                padding: '7px 13px',
                borderRadius: '7px',
                backgroundColor: 'transparent',
                border: `1px solid ${borderColor}`,
                color: subTextColor,
                fontSize: '12px',
                fontWeight: 600,
                cursor: saving ? 'not-allowed' : 'pointer'
              }}
            >
              <X size={13} />
              <span>Cancelar</span>
            </button>

            <button
              type="button"
              disabled={saving}
              onClick={handleSaveAndReembed}
              data-testid={`btn-save-edit-qa-${chunk.id}`}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '7px 14px',
                borderRadius: '7px',
                background: 'linear-gradient(135deg, #0d9488 0%, #2563eb 100%)',
                border: 'none',
                color: '#ffffff',
                fontSize: '12px',
                fontWeight: 700,
                cursor: saving ? 'not-allowed' : 'pointer',
                opacity: saving ? 0.7 : 1
              }}
            >
              {saving ? <Loader2 size={13} className="animate-spin" /> : <Database size={13} />}
              <span>{saving ? 'Enviando para o Vetorial...' : 'Salvar e Enviar ao Banco Vetorial'}</span>
            </button>
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <span style={{ fontSize: '13.5px', fontWeight: 700, color: textColor }}>
            ❓ {chunk.question_text}
          </span>
          <p style={{ margin: 0, fontSize: '12.5px', lineHeight: 1.5, color: subTextColor, whiteSpace: 'pre-wrap' }}>
            💡 {chunk.answer_text}
          </p>
        </div>
      )}
    </div>
  );
}
