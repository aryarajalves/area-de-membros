import React from 'react';

export default function AuditDeleteConfirmModal({
  deleteTarget,
  deleting,
  onCancel,
  onConfirm,
  cardBg,
  cardBorder,
  textColor,
  subTextColor,
}) {
  if (!deleteTarget) return null;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.72)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 99999,
      }}
      data-testid="audit-delete-confirm-modal"
    >
      <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '24px', maxWidth: '400px', width: '90%' }}>
        <h3 style={{ margin: '0 0 8px', fontSize: '17px', color: textColor }}>Excluir Registro de Auditoria?</h3>
        <p style={{ margin: '0 0 20px', fontSize: '13.5px', color: subTextColor }}>
          Deseja remover o registro #{deleteTarget.id} do histórico? Esta ação não pode ser desfeita.
        </p>
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
          <button type="button" className="secondary-btn" onClick={onCancel} disabled={deleting}>
            Cancelar
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={deleting}
            data-testid="confirm-delete-audit-btn"
            style={{ backgroundColor: '#ef4444', color: '#fff', border: 'none', borderRadius: '8px', padding: '8px 16px', fontWeight: 600, cursor: 'pointer' }}
          >
            {deleting ? 'Excluindo...' : 'Excluir'}
          </button>
        </div>
      </div>
    </div>
  );
}
