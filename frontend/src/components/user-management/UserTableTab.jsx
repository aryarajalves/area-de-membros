import React from 'react';
import {
  Trash2,
  Edit2,
  KeyRound,
  ChevronLeft,
  ChevronRight,
  MessageCircle,
  Lock,
  Unlock,
  Loader2,
} from 'lucide-react';
import OnlineStatusBadge, { OnlineStatusDot } from '../common/OnlineStatusBadge';
import UserTableFiltersBar from './UserTableFiltersBar';

export default function UserTableTab({
  currentUser,
  filteredUsers,
  paginatedUsers,
  userRoleFilter,
  setUserRoleFilter,
  userSearchTerm = '',
  setUserSearchTerm,
  userDdiFilter = 'all',
  setUserDdiFilter,
  userDddFilter = '',
  setUserDddFilter,
  userMonthFilter = 'all',
  setUserMonthFilter,
  userDateFilter = '',
  setUserDateFilter,
  userSortOrder = 'newest',
  setUserSortOrder,
  userLockedOnly = false,
  setUserLockedOnly,
  handleClearUserFilters,
  selectedUserIds,
  setSelectedUserIds,
  selectableUserIds,
  isAllUsersSelected,
  toggleSelectAllUsers,
  toggleSelectUser,
  handleBulkDeleteUsers,
  handleOpenEdit,
  handleRequestPasswordReset,
  handleUnlockUser,
  unlockingUserId = null,
  handleDeleteUser,
  usersPage,
  setUsersPage,
  totalUserPages,
  totalUsersCount,
  pageSize,
}) {
  const getWhatsAppUrl = (rawPhone) => {
    if (!rawPhone) return '#';
    const digits = rawPhone.replace(/\D/g, '');
    const fullDigits = digits.length <= 11 ? `55${digits}` : digits;
    return `https://wa.me/${fullDigits}`;
  };

  return (
    <div className="table-card" data-testid="users-table-view">
      <UserTableFiltersBar
        userSearchTerm={userSearchTerm}
        setUserSearchTerm={setUserSearchTerm}
        userRoleFilter={userRoleFilter}
        setUserRoleFilter={setUserRoleFilter}
        userDdiFilter={userDdiFilter}
        setUserDdiFilter={setUserDdiFilter}
        userDddFilter={userDddFilter}
        setUserDddFilter={setUserDddFilter}
        userMonthFilter={userMonthFilter}
        setUserMonthFilter={setUserMonthFilter}
        userDateFilter={userDateFilter}
        setUserDateFilter={setUserDateFilter}
        userSortOrder={userSortOrder}
        setUserSortOrder={setUserSortOrder}
        userLockedOnly={userLockedOnly}
        setUserLockedOnly={setUserLockedOnly}
        handleClearUserFilters={handleClearUserFilters}
        selectedUserIds={selectedUserIds}
        setSelectedUserIds={setSelectedUserIds}
        handleBulkDeleteUsers={handleBulkDeleteUsers}
        setUsersPage={setUsersPage}
      />

      <div className="users-table-wrapper">
        <table className="users-table">
          <thead>
            <tr>
              <th style={{ width: '40px', textAlign: 'center' }}>
                <input
                  type="checkbox"
                  className="table-checkbox"
                  checked={isAllUsersSelected}
                  onChange={toggleSelectAllUsers}
                  disabled={selectableUserIds.length === 0}
                  title="Selecionar todos os usuários da página"
                  data-testid="select-all-users-checkbox"
                />
              </th>
              <th>Nome</th>
              <th>E-mail</th>
              <th>WhatsApp</th>
              <th>Perfil</th>
              <th>Status</th>
              <th>Cadastrado em</th>
              <th className="table-actions-header">Ações</th>
            </tr>
          </thead>
          <tbody>
            {paginatedUsers.length === 0 ? (
              <tr>
                <td colSpan={8} className="empty-table-state">
                  Nenhum usuário encontrado com os filtros selecionados.
                </td>
              </tr>
            ) : (
              paginatedUsers.map((u) => {
                const isSuperAdmin = u.role === 'superadmin';
                const isSelf = currentUser?.id === u.id;
                const isSelected = selectedUserIds.includes(u.id);
                const isLoginLocked = Boolean(u.is_login_locked);
                const isUnlocking = unlockingUserId === u.id;

                return (
                  <tr
                    key={u.id}
                    data-testid={`user-row-${u.id}`}
                    style={
                      isLoginLocked
                        ? { backgroundColor: 'rgba(239, 68, 68, 0.08)' }
                        : undefined
                    }
                  >
                    <td style={{ textAlign: 'center' }}>
                      {!isSuperAdmin && !isSelf && (
                        <input
                          type="checkbox"
                          className="table-checkbox"
                          checked={isSelected}
                          onChange={() => toggleSelectUser(u.id)}
                          data-testid={`select-user-checkbox-${u.id}`}
                        />
                      )}
                    </td>
                    <td className="font-semibold">
                      <div style={{ display: 'inline-flex', alignItems: 'center', gap: '8px' }}>
                        <div style={{ position: 'relative', width: '28px', height: '28px', flexShrink: 0 }}>
                          {u.avatar_url ? (
                            <img src={u.avatar_url} alt={u.name} style={{ width: '28px', height: '28px', borderRadius: '50%', objectFit: 'cover' }} />
                          ) : (
                            <div style={{ width: '28px', height: '28px', borderRadius: '50%', backgroundColor: '#1e293b', color: '#93c5fd', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '12px', fontWeight: 700 }}>
                              {u.name ? u.name.charAt(0).toUpperCase() : '?'}
                            </div>
                          )}
                          <OnlineStatusDot isOnline={u.is_online} size={9} />
                        </div>
                        <span>{u.name}</span>
                      </div>
                    </td>
                    <td className="text-secondary">{u.email}</td>
                    <td>
                      {u.phone ? (
                        <a
                          href={getWhatsAppUrl(u.phone)}
                          target="_blank"
                          rel="noopener noreferrer"
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '6px',
                            color: '#22c55e',
                            textDecoration: 'none',
                            fontWeight: 600,
                            fontSize: '13px',
                          }}
                          title="Abrir conversa no WhatsApp"
                          data-testid={`user-whatsapp-link-${u.id}`}
                        >
                          <MessageCircle size={14} style={{ flexShrink: 0 }} />
                          <span>{u.phone}</span>
                        </a>
                      ) : (
                        <span className="text-muted" style={{ fontSize: '13px' }} data-testid={`user-no-whatsapp-${u.id}`}>
                          —
                        </span>
                      )}
                    </td>
                    <td>
                      <span
                        className={`badge badge-${u.role}`}
                        data-testid={`badge-role-${u.id}`}
                        style={
                          u.role === 'aluno' && u.is_internal_student
                            ? {
                                backgroundColor: 'rgba(139, 92, 246, 0.16)',
                                color: '#c4b5fd',
                                border: '1px solid rgba(139, 92, 246, 0.4)',
                              }
                            : undefined
                        }
                      >
                        {u.role === 'superadmin'
                          ? 'Super Admin'
                          : u.role === 'admin'
                            ? 'Admin'
                            : u.role === 'aluno' && u.is_internal_student
                              ? 'Aluno Interno'
                              : u.role === 'aluno'
                                ? 'Aluno'
                                : 'Usuário'}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', alignItems: 'flex-start' }}>
                        <OnlineStatusBadge isOnline={u.is_online} lastSeenAt={u.last_seen_at} size="sm" />
                        {isLoginLocked && (
                          <span
                            data-testid={`locked-status-badge-${u.id}`}
                            title="Conta temporariamente bloqueada por excesso de tentativas incorretas de senha"
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              padding: '3px 8px',
                              borderRadius: '999px',
                              fontSize: '11px',
                              fontWeight: 700,
                              color: '#fecaca',
                              backgroundColor: 'rgba(239, 68, 68, 0.22)',
                              border: '1px solid rgba(248, 113, 113, 0.55)',
                              whiteSpace: 'nowrap',
                            }}
                          >
                            <Lock size={11} />
                            <span>Bloqueado ({u.lockout_remaining_minutes || 1} min)</span>
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="text-secondary">
                      {new Date(u.created_at).toLocaleDateString('pt-BR')}
                    </td>
                    <td className="table-actions-cell">
                      {isSuperAdmin ? (
                        <div className="table-actions-group">
                          {isLoginLocked && handleUnlockUser ? (
                            <button
                              type="button"
                              onClick={() => handleUnlockUser(u)}
                              disabled={isUnlocking}
                              className="table-action-btn"
                              title="Resetar bloqueio de login por excesso de tentativas"
                              data-testid={`unlock-user-btn-${u.id}`}
                              style={{
                                backgroundColor: 'rgba(16, 185, 129, 0.18)',
                                color: '#6ee7b7',
                                border: '1px solid rgba(16, 185, 129, 0.5)',
                              }}
                            >
                              {isUnlocking ? <Loader2 size={13} className="spin" /> : <Unlock size={13} />}
                              <span>{isUnlocking ? 'Desbloqueando...' : 'Desbloquear'}</span>
                            </button>
                          ) : (
                            <span className="text-muted" title="O Super Admin é protegido de edição">Protegido</span>
                          )}
                        </div>
                      ) : (
                        <div className="table-actions-group">
                          {isLoginLocked && handleUnlockUser && (
                            <button
                              type="button"
                              onClick={() => handleUnlockUser(u)}
                              disabled={isUnlocking}
                              className="table-action-btn"
                              title="Resetar bloqueio de login por excesso de tentativas"
                              data-testid={`unlock-user-btn-${u.id}`}
                              style={{
                                backgroundColor: 'rgba(16, 185, 129, 0.18)',
                                color: '#6ee7b7',
                                border: '1px solid rgba(16, 185, 129, 0.5)',
                              }}
                            >
                              {isUnlocking ? <Loader2 size={13} className="spin" /> : <Unlock size={13} />}
                              <span>{isUnlocking ? 'Desbloqueando...' : 'Desbloquear'}</span>
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleOpenEdit(u)}
                            className="table-action-btn btn-secondary"
                            title="Alterar perfil"
                            data-testid={`edit-user-btn-${u.id}`}
                          >
                            <Edit2 size={13} />
                            <span>Editar</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRequestPasswordReset(u)}
                            className="table-action-btn btn-reset"
                            title="Redefinir senha"
                            data-testid={`reset-pass-btn-${u.id}`}
                          >
                            <KeyRound size={13} />
                            <span>Redefinir</span>
                          </button>
                          {!isSelf && (
                            <button
                              type="button"
                              onClick={() => handleDeleteUser(u.id, u.name)}
                              className="table-action-btn btn-danger"
                              title="Excluir usuário"
                              data-testid={`delete-user-btn-${u.id}`}
                            >
                              <Trash2 size={13} />
                              <span>Excluir</span>
                            </button>
                          )}
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Rodapé com Paginação de Usuários (20 por página) */}
      <div className="table-pagination-footer" data-testid="users-pagination">
        <span>
          {(() => {
            const totalCount = typeof totalUsersCount === 'number' ? totalUsersCount : filteredUsers.length;
            return (
              <>
                Mostrando {totalCount === 0 ? 0 : (usersPage - 1) * pageSize + 1} a {Math.min(usersPage * pageSize, totalCount)} de {totalCount} usuários
              </>
            );
          })()}
        </span>
        <div className="pagination-controls">
          <button
            type="button"
            className="pagination-btn"
            onClick={() => setUsersPage((prev) => Math.max(prev - 1, 1))}
            disabled={usersPage <= 1}
            data-testid="users-prev-page-btn"
          >
            <ChevronLeft size={16} />
            <span>Anterior</span>
          </button>
          <span className="pagination-page-indicator">
            Página {usersPage} de {totalUserPages}
          </span>
          <button
            type="button"
            className="pagination-btn"
            onClick={() => setUsersPage((prev) => Math.min(prev + 1, totalUserPages))}
            disabled={usersPage >= totalUserPages}
            data-testid="users-next-page-btn"
          >
            <span>Próximo</span>
            <ChevronRight size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}
