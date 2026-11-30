import React from 'react';
import { Trash2, Edit2, X, Check, Loader2, Clock } from 'lucide-react';

/** Card individual de uma anotação pessoal da aula, com edição inline e ações de exclusão. */
export default function LessonNoteCard({
  note,
  isEditing,
  editingContent,
  savingEdit,
  onStartEdit,
  onCancelEdit,
  onSaveEdit,
  onEditingContentChange,
  onEditKeyDown,
  onOpenDeleteModal,
  formatToBrasilia,
  isLightBg = false,
  textColor,
  subTextColor,
  cardBg,
  cardBorder,
  inputBg,
  badgeBg
}) {
  return (
    <div
      style={{
        backgroundColor: cardBg,
        border: cardBorder,
        borderRadius: '10px',
        padding: '14px 16px',
        backdropFilter: isLightBg ? 'none' : 'blur(8px)'
      }}
      data-testid={`lesson-note-badge-${note.id}`}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '8px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              backgroundColor: badgeBg,
              color: subTextColor,
              fontSize: '11px',
              fontWeight: 600,
              padding: '3px 8px',
              borderRadius: '6px'
            }}
            data-testid={`note-time-badge-${note.id}`}
          >
            <Clock size={11} style={{ color: '#38bdf8' }} />
            <span>{formatToBrasilia(note.created_at || note.updated_at)}</span>
          </span>
          {note.updated_at && note.updated_at !== note.created_at && (
            <span style={{ fontSize: '10.5px', color: subTextColor, fontStyle: 'italic' }}>
              (editado)
            </span>
          )}
        </div>

        {!isEditing && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <button
              type="button"
              onClick={() => onStartEdit(note)}
              title="Editar Anotação"
              style={{
                background: 'none',
                border: 'none',
                color: subTextColor,
                cursor: 'pointer',
                padding: '4px 6px',
                borderRadius: '4px',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '3px',
                fontSize: '11.5px'
              }}
              data-testid={`edit-note-btn-${note.id}`}
            >
              <Edit2 size={13} />
              <span>Editar</span>
            </button>

            <button
              type="button"
              onClick={() => onOpenDeleteModal(note.id)}
              title="Excluir Anotação"
              style={{
                background: 'none',
                border: 'none',
                color: '#ef4444',
                cursor: 'pointer',
                padding: '4px 6px',
                borderRadius: '4px',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '3px',
                fontSize: '11.5px'
              }}
              data-testid={`delete-note-btn-${note.id}`}
            >
              <Trash2 size={13} />
              <span>Excluir</span>
            </button>
          </div>
        )}
      </div>

      {isEditing ? (
        <div style={{ marginTop: '8px' }}>
          <textarea
            rows={3}
            value={editingContent}
            onChange={(e) => onEditingContentChange(e.target.value)}
            onKeyDown={(e) => onEditKeyDown(e, note.id)}
            style={{
              width: '100%',
              padding: '10px 12px',
              fontSize: '13px',
              color: textColor,
              lineHeight: '1.5',
              backgroundColor: inputBg,
              border: '1px solid #3b82f6',
              borderRadius: '6px',
              resize: 'vertical',
              boxSizing: 'border-box',
              outline: 'none',
              fontFamily: 'inherit'
            }}
            data-testid={`edit-note-textarea-${note.id}`}
          />
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', marginTop: '8px' }}>
            <button
              type="button"
              onClick={onCancelEdit}
              disabled={savingEdit}
              className="secondary-btn"
              style={{ fontSize: '12px', padding: '5px 12px' }}
              data-testid={`cancel-edit-btn-${note.id}`}
            >
              <X size={12} style={{ marginRight: '4px' }} />
              Cancelar
            </button>
            <button
              type="button"
              onClick={() => onSaveEdit(note.id)}
              disabled={savingEdit || !editingContent.trim()}
              className="primary-btn"
              style={{ fontSize: '12px', padding: '5px 12px' }}
              data-testid={`save-edit-btn-${note.id}`}
            >
              {savingEdit ? <Loader2 size={12} className="spin-animation" style={{ marginRight: '4px' }} /> : <Check size={12} style={{ marginRight: '4px' }} />}
              Salvar
            </button>
          </div>
        </div>
      ) : (
        <div
          style={{ fontSize: '13.5px', color: textColor, lineHeight: '1.6', whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}
          data-testid={`note-content-${note.id}`}
        >
          {note.content}
        </div>
      )}
    </div>
  );
}
