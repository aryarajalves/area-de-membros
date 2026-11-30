import React from 'react';
import {
  Trash2,
  Edit2,
  KeyRound,
  ChevronLeft,
  ChevronRight,
  MessageCircle,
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

                return (
                  <tr key={u.id} data-testid={`user-row-${u.id}`}>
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
                      <OnlineStatusBadge isOnline={u.is_online} lastSeenAt={u.last_seen_at} size="sm" />
                    </td>
                    <td className="text-secondary">
                      {new Date(u.created_at).toLocaleDateString('pt-BR')}
                    </td>
                    <td className="table-actions-cell">
                      {isSuperAdmin ? (
                        <span className="text-muted" title="O Super Admin é protegido de edição">Protegido</span>
                      ) : (
                        <div className="table-actions-group">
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
