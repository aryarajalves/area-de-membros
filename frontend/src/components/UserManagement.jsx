import React, { useState } from 'react';
import { UserPlus, Users, Mail, Link2 } from 'lucide-react';
import {
  ConfirmDeleteModal,
  UserTableTab,
  InviteTableTab,
  CreateInviteModal,
  CreateUserManualModal,
  EditUserRoleModal,
  ResetPasswordModal,
  LockedUsersAlertBanner,
  useUserManagement,
  useUserUnlock,
} from './user-management';

export default function UserManagement({ currentUser }) {
  const [isCreateUserModalOpen, setIsCreateUserModalOpen] = useState(false);
  const {
    activeSubTab,
    handleSelectSubTab,
    users,
    invites,
    fetchUsers,
    fetchInvites,
    modalOpen,
    setModalOpen,
    inviteRole,
    setInviteRole,
    expireHours,
    setExpireHours,
    generatedInvite,
    setGeneratedInvite,
    copied,
    error,
    setError,
    courses,
    selectedCourseIds,
    setSelectedCourseIds,
    blockedCourseIds,
    setBlockedCourseIds,
    courseAccessMap,
    setCourseAccessMap,
    handleCreateInvite,
    copyToClipboard,
    editModalOpen,
    setEditModalOpen,
    editingUser,
    selectedRole,
    setSelectedRole,
    editForm,
    setEditForm,
    savingEdit,
    handleOpenEdit,
    handleSaveRole,
    resetModalOpen,
    setResetModalOpen,
    resetData,
    resetCopied,
    handleRequestPasswordReset,
    copyResetLink,
    confirmDeleteModal,
    closeConfirmDeleteModal,
    handleDeleteUser,
    handleBulkDeleteUsers,
    handleDeleteInvite,
    handleBulkDeleteInvites,
    userRoleFilter,
    setUserRoleFilter,
    userSearchTerm,
    setUserSearchTerm,
    userDdiFilter,
    setUserDdiFilter,
    userDddFilter,
    setUserDddFilter,
    userMonthFilter,
    setUserMonthFilter,
    userDateFilter,
    setUserDateFilter,
    userSortOrder,
    setUserSortOrder,
    userLockedOnly,
    setUserLockedOnly,
    lockedUsersCount,
    handleClearUserFilters,
    inviteStatusFilter,
    setInviteStatusFilter,
    usersPage,
    setUsersPage,
    totalUserPages,
    totalUsersCount,
    filteredUsers,
    paginatedUsers,
    invitesPage,
    setInvitesPage,
    totalInvitePages,
    totalInvitesCount,
    filteredInvites,
    paginatedInvites,
    PAGE_SIZE,
    selectedUserIds,
    setSelectedUserIds,
    selectableUserIds,
    isAllUsersSelected,
    toggleSelectAllUsers,
    toggleSelectUser,
    selectedInviteIds,
    setSelectedInviteIds,
    paginatedInviteIds,
    isAllInvitesSelected,
    toggleSelectAllInvites,
    toggleSelectInvite,
    canCreate,
    addToast,
  } = useUserManagement(currentUser);

  const { unlockingUserId, handleUnlockUser } = useUserUnlock({ addToast, fetchUsers });

  const handleToggleLockedFilter = () => {
    handleSelectSubTab('users');
    setUserLockedOnly((prev) => !prev);
    setUsersPage(1);
    setSelectedUserIds([]);
  };

  return (
    <div className="users-page">
      <div className="page-header">
        <div>
          <h2>Gestão de Usuários</h2>
          <p>Gerencie o acesso da equipe e acompanhe os convites gerados.</p>
        </div>
        {canCreate && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={() => {
                const publicSignupUrl = `${window.location.origin}/cadastro`;
                if (navigator.clipboard?.writeText) {
                  navigator.clipboard.writeText(publicSignupUrl).catch(() => {});
                }
                addToast('Link de cadastro gratuito (/cadastro) copiado!', 'success');
              }}
              className="btn-secondary"
              data-testid="copy-public-signup-link-btn"
              title="Copiar link público para leads criarem conta gratuita na comunidade"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '8px',
                padding: '10px 14px',
                borderRadius: '10px',
                fontSize: '13.5px',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <Link2 size={16} />
              <span>Link Cadastro Gratuito</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setModalOpen(true);
                setGeneratedInvite(null);
                setError('');
                setSelectedCourseIds([]);
                setCourseAccessMap({});
              }}
              className="btn-secondary"
              data-testid="open-invite-modal-btn"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '8px',
                padding: '10px 14px',
                borderRadius: '10px',
                fontSize: '13.5px',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <Mail size={16} />
              <span>Gerar Convite</span>
            </button>

            <button
              type="button"
              onClick={() => setIsCreateUserModalOpen(true)}
              className="primary-btn"
              data-testid="open-create-user-modal-btn"
            >
              <UserPlus size={18} />
              <span>Criar Usuário</span>
            </button>
          </div>
        )}
      </div>

      {/* Alerta destacado quando há contas bloqueadas por tentativas incorretas de login */}
      <LockedUsersAlertBanner
        lockedUsersCount={lockedUsersCount}
        userLockedOnly={userLockedOnly}
        onToggleLockedFilter={handleToggleLockedFilter}
      />

      {/* Navegação entre as 2 Abas */}
      <div className="sub-tabs-container">
        <button
          type="button"
          className={`sub-tab-btn ${activeSubTab === 'users' ? 'active' : ''}`}
          onClick={() => handleSelectSubTab('users')}
          data-testid="tab-users-btn"
        >
          <Users size={16} />
          <span>Usuários Criados ({totalUsersCount})</span>
        </button>
        <button
          type="button"
          className={`sub-tab-btn ${activeSubTab === 'invites' ? 'active' : ''}`}
          onClick={() => {
            handleSelectSubTab('invites');
            fetchInvites();
          }}
          data-testid="tab-invites-btn"
        >
          <Mail size={16} />
          <span>Convites Gerados ({totalInvitesCount})</span>
        </button>
      </div>

      {/* ABA 1: Usuários Criados */}
      {activeSubTab === 'users' && (
        <UserTableTab
          currentUser={currentUser}
          filteredUsers={filteredUsers}
          paginatedUsers={paginatedUsers}
          userRoleFilter={userRoleFilter}
          setUserRoleFilter={setUserRoleFilter}
          userSearchTerm={userSearchTerm}
          setUserSearchTerm={setUserSearchTerm}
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
          selectableUserIds={selectableUserIds}
          isAllUsersSelected={isAllUsersSelected}
          toggleSelectAllUsers={toggleSelectAllUsers}
          toggleSelectUser={toggleSelectUser}
          handleBulkDeleteUsers={handleBulkDeleteUsers}
          handleOpenEdit={handleOpenEdit}
          handleRequestPasswordReset={handleRequestPasswordReset}
          handleUnlockUser={handleUnlockUser}
          unlockingUserId={unlockingUserId}
          handleDeleteUser={handleDeleteUser}
          usersPage={usersPage}
          setUsersPage={setUsersPage}
          totalUserPages={totalUserPages}
          totalUsersCount={totalUsersCount}
          pageSize={PAGE_SIZE}
        />
      )}

      {/* ABA 2: Convites Gerados */}
      {activeSubTab === 'invites' && (
        <InviteTableTab
          filteredInvites={filteredInvites}
          paginatedInvites={paginatedInvites}
          inviteStatusFilter={inviteStatusFilter}
          setInviteStatusFilter={setInviteStatusFilter}
          selectedInviteIds={selectedInviteIds}
          setSelectedInviteIds={setSelectedInviteIds}
          paginatedInviteIds={paginatedInviteIds}
          isAllInvitesSelected={isAllInvitesSelected}
          toggleSelectAllInvites={toggleSelectAllInvites}
          toggleSelectInvite={toggleSelectInvite}
          handleBulkDeleteInvites={handleBulkDeleteInvites}
          handleDeleteInvite={handleDeleteInvite}
          copyToClipboard={copyToClipboard}
          invitesPage={invitesPage}
          setInvitesPage={setInvitesPage}
          totalInvitePages={totalInvitePages}
          totalInvitesCount={totalInvitesCount}
          pageSize={PAGE_SIZE}
        />
      )}

      {/* Modais */}
      <CreateInviteModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        onSubmit={handleCreateInvite}
        error={error}
        inviteRole={inviteRole}
        setInviteRole={setInviteRole}
        expireHours={expireHours}
        setExpireHours={setExpireHours}
        courses={courses}
        selectedCourseIds={selectedCourseIds}
        setSelectedCourseIds={setSelectedCourseIds}
        blockedCourseIds={blockedCourseIds}
        setBlockedCourseIds={setBlockedCourseIds}
        courseAccessMap={courseAccessMap}
        setCourseAccessMap={setCourseAccessMap}
        generatedInvite={generatedInvite}
        copied={copied}
        onCopy={() => copyToClipboard()}
        onFinish={() => {
          setGeneratedInvite(null);
          setModalOpen(false);
          fetchUsers();
          fetchInvites();
        }}
        onRedirect={() => addToast('Redirecionando para tela de cadastro...', 'info')}
      />

      <EditUserRoleModal
        isOpen={editModalOpen}
        onClose={() => setEditModalOpen(false)}
        editingUser={editingUser}
        selectedRole={selectedRole}
        setSelectedRole={setSelectedRole}
        editForm={editForm}
        setEditForm={setEditForm}
        savingEdit={savingEdit}
        courses={courses}
        selectedCourseIds={selectedCourseIds}
        setSelectedCourseIds={setSelectedCourseIds}
        blockedCourseIds={blockedCourseIds}
        setBlockedCourseIds={setBlockedCourseIds}
        courseAccessMap={courseAccessMap}
        setCourseAccessMap={setCourseAccessMap}
        onSave={handleSaveRole}
      />

      <ResetPasswordModal
        isOpen={resetModalOpen}
        onClose={() => setResetModalOpen(false)}
        resetData={resetData}
        resetCopied={resetCopied}
        onCopyResetLink={copyResetLink}
        onRedirect={() => addToast('Abrindo tela de redefinição de senha...', 'info')}
      />

      <CreateUserManualModal
        isOpen={isCreateUserModalOpen}
        onClose={() => setIsCreateUserModalOpen(false)}
        onSuccess={() => {
          fetchUsers();
          handleSelectSubTab('users');
        }}
        courses={courses}
        addToast={addToast}
      />

      <ConfirmDeleteModal
        isOpen={confirmDeleteModal.isOpen}
        title={confirmDeleteModal.title}
        message={confirmDeleteModal.message}
        loading={confirmDeleteModal.loading}
        onConfirm={confirmDeleteModal.confirmAction}
        onClose={closeConfirmDeleteModal}
      />
    </div>
  );
}
