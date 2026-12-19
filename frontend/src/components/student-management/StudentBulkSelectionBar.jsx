import React from 'react';
import { Bot, CheckSquare, Square, X } from 'lucide-react';

export default function StudentBulkSelectionBar({
  pageCount = 0,
  selectedCount = 0,
  totalStudents = 0,
  allPageSelected = false,
  applyToAllDatabase = false,
  onToggleSelectPage,
  onToggleApplyAllDatabase,
  onClearSelection,
  onOpenBulkEdit,
  isLightBg = false,
}) {
  if (pageCount === 0) return null;

  const borderCol = isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.1)';
  const bgCol = selectedCount > 0 || applyToAllDatabase
    ? (isLightBg ? 'rgba(124, 58, 237, 0.08)' : 'rgba(124, 58, 237, 0.14)')
    : (isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.03)');
  const textCol = isLightBg ? '#0f172a' : '#f8fafc';
  const mutedCol = isLightBg ? '#64748b' : '#94a3b8';

  const hasSelection = selectedCount > 0 || applyToAllDatabase;

  return (
    <div
      data-testid="student-bulk-selection-bar"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '12px',
        padding: '10px 14px',
        marginBottom: '14px',
        borderRadius: '10px',
        backgroundColor: bgCol,
        border: `1px solid ${hasSelection ? 'rgba(168, 85, 247, 0.4)' : borderCol}`,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
        <button
          type="button"
          onClick={onToggleSelectPage}
          data-testid="bulk-select-page-btn"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            background: 'transparent',
            border: 'none',
            color: textCol,
            fontSize: '0.84rem',
            fontWeight: 600,
            cursor: 'pointer',
            padding: '2px 0',
          }}
        >
          {allPageSelected || applyToAllDatabase ? (
            <CheckSquare size={17} color="#a855f7" />
          ) : (
            <Square size={17} color={mutedCol} />
          )}
          <span>
            {applyToAllDatabase
              ? `Todos os alunos (${totalStudents}) selecionados`
              : allPageSelected
                ? `Página selecionada (${selectedCount})`
                : `Selecionar página (${pageCount})`}
          </span>
        </button>

        {!applyToAllDatabase && totalStudents > pageCount && (
          <button
            type="button"
            onClick={onToggleApplyAllDatabase}
            data-testid="bulk-select-all-students-btn"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#a78bfa',
              fontSize: '0.8rem',
              fontWeight: 600,
              cursor: 'pointer',
              textDecoration: 'underline',
              padding: 0,
            }}
          >
            Selecionar todos os {totalStudents} alunos
          </button>
        )}

        {hasSelection && !applyToAllDatabase && (
          <span style={{ fontSize: '0.8rem', color: mutedCol }} data-testid="bulk-selected-count">
            {selectedCount} {selectedCount === 1 ? 'aluno selecionado' : 'alunos selecionados'}
          </span>
        )}
      </div>

      {hasSelection && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <button
            type="button"
            onClick={onOpenBulkEdit}
            data-testid="open-bulk-ai-tutor-btn"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '7px',
              padding: '7px 14px',
              borderRadius: '8px',
              border: '1px solid rgba(168, 85, 247, 0.5)',
              background: 'linear-gradient(135deg, #7c3aed 0%, #6366f1 100%)',
              color: '#ffffff',
              fontSize: '0.82rem',
              fontWeight: 700,
              cursor: 'pointer',
              boxShadow: '0 4px 12px rgba(124, 58, 237, 0.3)',
            }}
          >
            <Bot size={15} />
            <span>
              Editar Tutor IA ({applyToAllDatabase ? `Todos: ${totalStudents}` : selectedCount})
            </span>
          </button>

          <button
            type="button"
            onClick={onClearSelection}
            data-testid="bulk-clear-selection-btn"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              padding: '7px 10px',
              borderRadius: '8px',
              border: `1px solid ${borderCol}`,
              background: 'transparent',
              color: mutedCol,
              fontSize: '0.8rem',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <X size={14} /> Limpar
          </button>
        </div>
      )}
    </div>
  );
}
