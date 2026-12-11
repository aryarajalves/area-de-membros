import React from 'react';
import { ShieldAlert, Filter, X } from 'lucide-react';

export default function LockedUsersAlertBanner({
  lockedUsersCount = 0,
  userLockedOnly = false,
  onToggleLockedFilter,
}) {
  if (!lockedUsersCount && !userLockedOnly) return null;

  return (
    <div
      data-testid="locked-users-alert-banner"
      role="alert"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: '14px',
        flexWrap: 'wrap',
        padding: '12px 16px',
        marginBottom: '16px',
        borderRadius: '12px',
        background: 'linear-gradient(135deg, rgba(239, 68, 68, 0.16), rgba(245, 158, 11, 0.10))',
        border: '1px solid rgba(239, 68, 68, 0.45)',
        boxShadow: '0 0 18px rgba(239, 68, 68, 0.12)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 }}>
        <div
          style={{
            width: '36px',
            height: '36px',
            borderRadius: '10px',
            backgroundColor: 'rgba(239, 68, 68, 0.2)',
            border: '1px solid rgba(239, 68, 68, 0.4)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#fca5a5',
            flexShrink: 0,
          }}
        >
          <ShieldAlert size={20} />
        </div>
        <div>
          <div style={{ fontWeight: 700, fontSize: '14px', color: '#fecaca' }}>
            {lockedUsersCount === 1
              ? '1 usuário está com a conta temporariamente bloqueada por tentativas incorretas de login'
              : `${lockedUsersCount} usuários estão com a conta temporariamente bloqueada por tentativas incorretas de login`}
          </div>
          <div style={{ fontSize: '12.5px', color: '#fca5a5', opacity: 0.9, marginTop: '2px' }}>
            Clique em &quot;Desbloquear&quot; na linha do usuário para liberar o acesso imediatamente.
          </div>
        </div>
      </div>

      <button
        type="button"
        onClick={onToggleLockedFilter}
        data-testid="toggle-locked-users-filter-btn"
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '6px',
          padding: '8px 14px',
          borderRadius: '8px',
          border: userLockedOnly
            ? '1px solid rgba(148, 163, 184, 0.4)'
            : '1px solid rgba(248, 113, 113, 0.55)',
          backgroundColor: userLockedOnly
            ? 'rgba(30, 41, 59, 0.85)'
            : 'rgba(239, 68, 68, 0.24)',
          color: '#fef2f2',
          fontSize: '12.5px',
          fontWeight: 600,
          cursor: 'pointer',
          flexShrink: 0,
        }}
      >
        {userLockedOnly ? <X size={14} /> : <Filter size={14} />}
        <span>{userLockedOnly ? 'Mostrar todos os usuários' : 'Ver bloqueados'}</span>
      </button>
    </div>
  );
}
