import React from 'react';
import { Users, UserCheck } from 'lucide-react';

export default function CreateInviteCollectiveOptions({
  inviteRole,
  maxUsesMode,
  setMaxUsesMode,
  maxUsesCustom,
  setMaxUsesCustom,
  allowExistingUsers,
  setAllowExistingUsers,
}) {
  return (
    <>
      <div className="form-group" data-testid="invite-max-uses-section">
        <label htmlFor="invite-max-uses-mode" style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
          <Users size={15} color="#2563eb" />
          <span>Quantidade de usos do link</span>
        </label>
        <select
          id="invite-max-uses-mode"
          value={maxUsesMode}
          onChange={(e) => setMaxUsesMode(e.target.value)}
          data-testid="invite-max-uses-select"
        >
          <option value="single">Uso único (1 pessoa)</option>
          <option value="unlimited">Ilimitado (várias pessoas)</option>
          <option value="custom">Limite personalizado (X pessoas)</option>
        </select>

        {maxUsesMode === 'custom' && (
          <div style={{ marginTop: '8px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <input
              type="number"
              min="2"
              max="100000"
              value={maxUsesCustom}
              onChange={(e) => setMaxUsesCustom(e.target.value)}
              placeholder="Ex: 50"
              data-testid="invite-max-uses-custom-input"
              style={{ width: '110px' }}
            />
            <small className="help-text" style={{ margin: 0 }}>
              pessoas poderão utilizar este mesmo link.
            </small>
          </div>
        )}
      </div>

      {inviteRole === 'aluno' && (
        <div
          className="form-group"
          data-testid="invite-allow-existing-section"
          style={{
            padding: '10px 12px',
            borderRadius: '10px',
            border: allowExistingUsers ? '1px solid rgba(16, 185, 129, 0.45)' : '1px solid rgba(148, 163, 184, 0.25)',
            background: allowExistingUsers ? 'rgba(16, 185, 129, 0.08)' : 'rgba(148, 163, 184, 0.05)',
          }}
        >
          <label
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '10px',
              cursor: 'pointer',
              margin: 0,
            }}
          >
            <input
              type="checkbox"
              checked={Boolean(allowExistingUsers)}
              onChange={(e) => setAllowExistingUsers(e.target.checked)}
              data-testid="invite-allow-existing-checkbox"
              style={{ marginTop: '3px', width: '16px', height: '16px', cursor: 'pointer', flexShrink: 0 }}
            />
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontWeight: 600, fontSize: '13px' }}>
                <UserCheck size={14} color={allowExistingUsers ? '#10b981' : '#64748b'} />
                <span>Liberar curso também para quem já possui conta</span>
              </div>
              <small className="help-text" style={{ display: 'block', marginTop: '2px' }}>
                Se alguém que já tem conta abrir este link, será direcionado para o login e receberá o acesso ao(s) curso(s) automaticamente ao entrar.
              </small>
            </div>
          </label>
        </div>
      )}
    </>
  );
}
