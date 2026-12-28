import { useState, useEffect, useCallback } from 'react';
import { useToast } from '../../context/ToastContext';
import {
  deleteUserApi,
  bulkDeleteUsersApi,
  deleteInviteApi,
  bulkDeleteInvitesApi,
  createInviteApi,
  updateUserRoleApi,
  requestPasswordResetApi,
} from './userManagementApi';
import { filterUsersList } from './userFilterUtils';
import { fetchUsersPageApi, fetchInvitesPageApi } from './userPaginationApi';

export function useUserManagement(currentUser) {
  const [activeSubTab, setActiveSubTab] = useState(() => {
    return localStorage.getItem('active_subtab_usermanagement') || 'users';
  });

  const handleSelectSubTab = (subTab) => {
    setActiveSubTab(subTab);
    localStorage.setItem('active_subtab_usermanagement', subTab);
  };

  const [users, setUsers] = useState([]);
  const [invites, setInvites] = useState([]);
  const [courses, setCourses] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [inviteRole, setInviteRole] = useState('aluno');
  const [selectedCourseIds, setSelectedCourseIds] = useState([]);
  const [blockedCourseIds, setBlockedCourseIds] = useState([]);
  const [courseAccessMap, setCourseAccessMap] = useState({});
  const [expireHours, setExpireHours] = useState(24);
  const [generatedInvite, setGeneratedInvite] = useState(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');

  // Edição de Usuário
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [selectedRole, setSelectedRole] = useState('aluno');
  const [editForm, setEditForm] = useState({ name: '', email: '', phone: '' });
  const [savingEdit, setSavingEdit] = useState(false);

  // Redefinição de Senha
  const [resetModalOpen, setResetModalOpen] = useState(false);
  const [resetData, setResetData] = useState(null);
  const [resetCopied, setResetCopied] = useState(false);

  // Seleção Múltipla
  const [selectedUserIds, setSelectedUserIds] = useState([]);
  const [selectedInviteIds, setSelectedInviteIds] = useState([]);

  // Filtros
  const [userRoleFilter, setUserRoleFilter] = useState('all');
  const [userSearchTerm, setUserSearchTerm] = useState('');
  const [userDdiFilter, setUserDdiFilter] = useState('all');
  const [userDddFilter, setUserDddFilter] = useState('');
  const [userMonthFilter, setUserMonthFilter] = useState('all');
  const [userDateFilter, setUserDateFilter] = useState('');
  const [userSortOrder, setUserSortOrder] = useState('newest');
  const [userLockedOnly, setUserLockedOnly] = useState(false);
  const [inviteStatusFilter, setInviteStatusFilter] = useState('all');

  const handleClearUserFilters = () => {
    setUserRoleFilter('all');
    setUserSearchTerm('');
    setUserDdiFilter('all');
    setUserDddFilter('');
    setUserMonthFilter('all');
    setUserDateFilter('');
    setUserSortOrder('newest');
    setUserLockedOnly(false);
    setUsersPage(1);
    setSelectedUserIds([]);
  };

  // Paginação (20 por página)
  const [usersPage, setUsersPage] = useState(1);
  const [invitesPage, setInvitesPage] = useState(1);
  const [serverUsersState, setServerUsersState] = useState({ paginated: false, total: 0, totalPages: 1, lockedCount: 0 });
  const [serverInvitesState, setServerInvitesState] = useState({ paginated: false, total: 0, totalPages: 1 });
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [debouncedDdd, setDebouncedDdd] = useState('');
  const PAGE_SIZE = 20;

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(userSearchTerm);
      setDebouncedDdd(userDddFilter);
    }, 250);
    return () => clearTimeout(t);
  }, [userSearchTerm, userDddFilter]);

  // Modal de Confirmação de Exclusão
  const [confirmDeleteModal, setConfirmDeleteModal] = useState({
    isOpen: false,
    title: '',
    message: '',
    confirmAction: null,
    loading: false,
  });

  const { addToast } = useToast();

  const fetchUsers = useCallback(async () => {
    try {
      const result = await fetchUsersPageApi({
        page: usersPage,
        limit: PAGE_SIZE,
        search: debouncedSearch,
        role: userRoleFilter,
        ddi: userDdiFilter,
        ddd: debouncedDdd,
        month: userMonthFilter,
        date: userDateFilter,
        sort: userSortOrder,
        lockedOnly: userLockedOnly,
        token: localStorage.getItem('auth_token'),
      });
      if (result) {
        setUsers(result.items);
        setServerUsersState({
          paginated: result.isServerPaginated,
          total: result.total,
          totalPages: result.total_pages,
          lockedCount: result.locked_count ?? 0,
        });
      }
    } catch (err) { console.error(err); }
  }, [usersPage, debouncedSearch, userRoleFilter, userDdiFilter, debouncedDdd, userMonthFilter, userDateFilter, userSortOrder, userLockedOnly]);

  const fetchInvites = useCallback(async () => {
    try {
      const result = await fetchInvitesPageApi({
        page: invitesPage,
        limit: PAGE_SIZE,
        status: inviteStatusFilter,
        token: localStorage.getItem('auth_token'),
      });
      if (result) {
        setInvites(result.items);
        setServerInvitesState({
          paginated: result.isServerPaginated,
          total: result.total,
          totalPages: result.total_pages,
        });
      }
    } catch (err) { console.error(err); }
  }, [invitesPage, inviteStatusFilter]);

  const fetchCourses = async () => {
    try {
      const res = await fetch('/api/v1/courses', { headers: { Authorization: `Bearer ${localStorage.getItem('auth_token')}` } });
      if (res.ok) setCourses(await res.json());
    } catch (err) { console.error(err); }
  };

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  useEffect(() => {
    fetchCourses();
  }, [currentUser]);

  useEffect(() => {
    if (currentUser?.role === 'superadmin' || currentUser?.role === 'admin') {
      fetchInvites();
    }
  }, [currentUser, fetchInvites]);

  const handleCreateInvite = async (e, extraOpts = {}) => {
    e.preventDefault();
    setError('');
    const token = localStorage.getItem('auth_token');
    const courseAccessList = selectedCourseIds.map((cid) => ({
      course_id: cid,
      access_duration: courseAccessMap[cid] || 'lifetime',
    }));
    try {
      const data = await createInviteApi({
        role: inviteRole,
        duration_hours: Number(expireHours),
        course_ids: inviteRole === 'aluno' ? selectedCourseIds : undefined,
        course_access: inviteRole === 'aluno' ? courseAccessList : undefined,
        max_uses: extraOpts.max_uses ?? 1,
        allow_existing_users: Boolean(extraOpts.allow_existing_users),
      }, token);
      const fullUrl = `${window.location.origin}/register?token=${data.token}`;
      setGeneratedInvite({ ...data, fullUrl });
      addToast('Convite gerado com sucesso!', 'success');
      fetchInvites();
    } catch (err) {
      const msg = err.message || 'Erro ao criar convite.';
      addToast(msg, 'error');
      setError(msg);
    }
  };

  const copyToClipboard = (textToCopy) => {
    const url = textToCopy || generatedInvite?.fullUrl;
    if (url) {
      navigator.clipboard.writeText(url);
      setCopied(true);
      addToast('Link copiado!', 'success');
      setTimeout(() => setCopied(false), 2500);
    }
  };

  const handleOpenEdit = (user) => {
    setEditingUser(user);
    const effectiveRole =
      user.role === 'user'
        ? 'aluno'
        : user.role === 'aluno' && user.is_internal_student
          ? 'aluno_interno'
          : user.role;
    setSelectedRole(effectiveRole);
    setEditForm({ name: user.name || '', email: user.email || '', phone: user.phone || '' });
    setSelectedCourseIds(user.course_ids || []);
    setBlockedCourseIds(user.blocked_course_ids || []);
    const map = {};
    (user.course_access || []).forEach((item) => {
      map[item.course_id] = item.access_duration || 'lifetime';
    });
    (user.course_ids || []).forEach((cid) => {
      if (!map[cid]) map[cid] = 'lifetime';
    });
    setCourseAccessMap(map);
    setEditModalOpen(true);
  };

  const handleSaveRole = async (e) => {
    e.preventDefault();
    if (!editingUser || savingEdit) return;
    const trimmedName = (editForm.name || '').trim();
    const trimmedEmail = (editForm.email || '').trim();
    const trimmedPhone = (editForm.phone || '').trim();
    if (trimmedName.length < 2) return addToast('O nome deve ter no mínimo 2 caracteres.', 'error');
    if (!trimmedEmail) return addToast('Informe um e-mail válido.', 'error');
    const token = localStorage.getItem('auth_token');
    const courseAccessList = selectedCourseIds.map((cid) => ({ course_id: cid, access_duration: courseAccessMap[cid] || 'lifetime' }));
    setSavingEdit(true);
    try {
      const isStudentProfile = selectedRole === 'aluno' || selectedRole === 'aluno_interno';
      await updateUserRoleApi(editingUser.id, {
        role: selectedRole,
        name: trimmedName,
        email: trimmedEmail,
        phone: trimmedPhone,
        course_ids: isStudentProfile ? selectedCourseIds : [],
        course_access: isStudentProfile ? courseAccessList : [],
        blocked_course_ids: isStudentProfile ? blockedCourseIds : [],
      }, token);
      addToast(`Dados de ${trimmedName} atualizados com sucesso!`, 'success');
      setEditModalOpen(false);
      setEditingUser(null);
      fetchUsers();
    } catch (err) {
      addToast(err.message || 'Erro ao atualizar usuário.', 'error');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleRequestPasswordReset = async (user) => {
    const token = localStorage.getItem('auth_token');
    try {
      const data = await requestPasswordResetApi(user.id, token);
      const fullUrl = `${window.location.origin}${data.reset_url}`;
      setResetData({ ...data, fullUrl });
      setResetModalOpen(true);
      addToast('Link de redefinição gerado!', 'success');
    } catch (err) {
      addToast(err.message || 'Erro ao gerar link de redefinição.', 'error');
    }
  };

  const copyResetLink = () => {
    if (resetData?.fullUrl) {
      navigator.clipboard.writeText(resetData.fullUrl);
      setResetCopied(true);
      addToast('Link de redefinição copiado!', 'success');
      setTimeout(() => setResetCopied(false), 2500);
    }
  };

  const closeConfirmDeleteModal = () => {
    setConfirmDeleteModal({
      isOpen: false,
      title: '',
      message: '',
      confirmAction: null,
      loading: false,
    });
  };

  const handleDeleteUser = (userId, userName) => {
    setConfirmDeleteModal({
      isOpen: true,
      title: 'Excluir Usuário',
      message: `Tem certeza que deseja excluir o usuário "${userName}"? Esta ação é irreversível.`,
      confirmAction: async () => {
        setConfirmDeleteModal((prev) => ({ ...prev, loading: true }));
        try {
          await deleteUserApi(userId, localStorage.getItem('auth_token'));
          addToast('Usuário excluído com sucesso!', 'success');
          setSelectedUserIds((prev) => prev.filter((id) => id !== userId));
          closeConfirmDeleteModal();
          fetchUsers();
        } catch (err) {
          addToast(err.message || 'Erro ao excluir usuário.', 'error');
          setConfirmDeleteModal((prev) => ({ ...prev, loading: false }));
        }
      },
      loading: false,
    });
  };

  const handleBulkDeleteUsers = () => {
    if (selectedUserIds.length === 0) return;
    setConfirmDeleteModal({
      isOpen: true,
      title: 'Excluir Usuários Selecionados',
      message: `Tem certeza que deseja excluir os ${selectedUserIds.length} usuário(s) selecionado(s)? Esta ação é irreversível.`,
      confirmAction: async () => {
        setConfirmDeleteModal((prev) => ({ ...prev, loading: true }));
        try {
          const data = await bulkDeleteUsersApi(selectedUserIds, localStorage.getItem('auth_token'));
          addToast(data.message || 'Usuários excluídos com sucesso!', 'success');
          setSelectedUserIds([]);
          closeConfirmDeleteModal();
          fetchUsers();
        } catch (err) {
          addToast(err.message || 'Erro ao excluir usuários.', 'error');
          setConfirmDeleteModal((prev) => ({ ...prev, loading: false }));
        }
      },
      loading: false,
    });
  };

  const handleDeleteInvite = (inviteId) => {
    setConfirmDeleteModal({
      isOpen: true,
      title: 'Excluir Convite',
      message: 'Tem certeza que deseja excluir este convite? Ele não poderá mais ser utilizado.',
      confirmAction: async () => {
        setConfirmDeleteModal((prev) => ({ ...prev, loading: true }));
        try {
          await deleteInviteApi(inviteId, localStorage.getItem('auth_token'));
          addToast('Convite excluído com sucesso!', 'success');
          setSelectedInviteIds((prev) => prev.filter((id) => id !== inviteId));
          closeConfirmDeleteModal();
          fetchInvites();
        } catch (err) {
          addToast(err.message || 'Erro ao excluir convite.', 'error');
          setConfirmDeleteModal((prev) => ({ ...prev, loading: false }));
        }
      },
      loading: false,
    });
  };

  const handleBulkDeleteInvites = () => {
    if (selectedInviteIds.length === 0) return;
    setConfirmDeleteModal({
      isOpen: true,
      title: 'Excluir Convites Selecionados',
      message: `Tem certeza que deseja excluir os ${selectedInviteIds.length} convite(s) selecionado(s)? Esta ação é irreversível.`,
      confirmAction: async () => {
        setConfirmDeleteModal((prev) => ({ ...prev, loading: true }));
        try {
          const data = await bulkDeleteInvitesApi(selectedInviteIds, token);
          addToast(data.message || 'Convites excluídos com sucesso!', 'success');
          setSelectedInviteIds([]);
          closeConfirmDeleteModal();
          fetchInvites();
        } catch (err) {
          addToast(err.message || 'Erro ao excluir convites.', 'error');
          setConfirmDeleteModal((prev) => ({ ...prev, loading: false }));
        }
      },
      loading: false,
    });
  };

  // Filtros e ordenação (quando servidor já pagina, não refiltra/fatia localmente)
  const baseFilteredUsers = serverUsersState.paginated
    ? users
    : filterUsersList(users, {
        searchTerm: userSearchTerm,
        roleFilter: userRoleFilter,
        ddiFilter: userDdiFilter,
        dddFilter: userDddFilter,
        monthFilter: userMonthFilter,
        dateFilter: userDateFilter,
        sortOrder: userSortOrder,
      });
  const filteredUsers = !serverUsersState.paginated && userLockedOnly
    ? baseFilteredUsers.filter((u) => u.is_login_locked)
    : baseFilteredUsers;
  const lockedUsersCount = serverUsersState.paginated
    ? serverUsersState.lockedCount
    : users.filter((u) => u.is_login_locked).length;
  const filteredInvites = serverInvitesState.paginated
    ? invites
    : invites.filter((inv) => {
        if (inviteStatusFilter === 'all') return true;
        if (inviteStatusFilter === 'used') return inv.is_used;
        if (inviteStatusFilter === 'expired') return !inv.is_used && inv.is_expired;
        if (inviteStatusFilter === 'pending') return !inv.is_used && !inv.is_expired;
        return true;
      });

  // Paginação real do servidor (com fallback para mocks legados em array)
  const totalUsersCount = serverUsersState.paginated ? serverUsersState.total : filteredUsers.length;
  const totalUserPages = serverUsersState.paginated
    ? serverUsersState.totalPages
    : (Math.ceil(filteredUsers.length / PAGE_SIZE) || 1);
  const paginatedUsers = serverUsersState.paginated
    ? users
    : filteredUsers.slice((usersPage - 1) * PAGE_SIZE, usersPage * PAGE_SIZE);

  const totalInvitesCount = serverInvitesState.paginated ? serverInvitesState.total : filteredInvites.length;
  const totalInvitePages = serverInvitesState.paginated
    ? serverInvitesState.totalPages
    : (Math.ceil(filteredInvites.length / PAGE_SIZE) || 1);
  const paginatedInvites = serverInvitesState.paginated
    ? invites
    : filteredInvites.slice((invitesPage - 1) * PAGE_SIZE, invitesPage * PAGE_SIZE);

  const selectableUserIds = paginatedUsers.filter((u) => u.role !== 'superadmin').map((u) => u.id);
  const isAllUsersSelected = selectableUserIds.length > 0 && selectableUserIds.every((id) => selectedUserIds.includes(id));

  const toggleSelectAllUsers = () => {
    if (isAllUsersSelected) {
      setSelectedUserIds((prev) => prev.filter((id) => !selectableUserIds.includes(id)));
    } else {
      setSelectedUserIds((prev) => Array.from(new Set([...prev, ...selectableUserIds])));
    }
  };

  const toggleSelectUser = (id) => {
    setSelectedUserIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const paginatedInviteIds = paginatedInvites.map((i) => i.id);
  const isAllInvitesSelected = paginatedInviteIds.length > 0 && paginatedInviteIds.every((id) => selectedInviteIds.includes(id));

  const toggleSelectAllInvites = () => {
    if (isAllInvitesSelected) {
      setSelectedInviteIds((prev) => prev.filter((id) => !paginatedInviteIds.includes(id)));
    } else {
      setSelectedInviteIds((prev) => Array.from(new Set([...prev, ...paginatedInviteIds])));
    }
  };

  const toggleSelectInvite = (id) => {
    setSelectedInviteIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const canCreate = currentUser?.role === 'superadmin' || currentUser?.role === 'admin';

  return {
    activeSubTab, handleSelectSubTab, users, invites, courses,
    selectedCourseIds, setSelectedCourseIds, blockedCourseIds, setBlockedCourseIds, courseAccessMap, setCourseAccessMap,
    fetchUsers, fetchInvites, fetchCourses,
    modalOpen, setModalOpen, inviteRole, setInviteRole, expireHours, setExpireHours,
    generatedInvite, setGeneratedInvite, copied, error, setError,
    handleCreateInvite, copyToClipboard,
    editModalOpen, setEditModalOpen, editingUser, selectedRole, setSelectedRole,
    editForm, setEditForm, savingEdit, handleOpenEdit, handleSaveRole,
    resetModalOpen, setResetModalOpen, resetData, resetCopied,
    handleRequestPasswordReset, copyResetLink,
    confirmDeleteModal, closeConfirmDeleteModal, handleDeleteUser, handleBulkDeleteUsers,
    handleDeleteInvite, handleBulkDeleteInvites,
    userRoleFilter, setUserRoleFilter, userSearchTerm, setUserSearchTerm,
    userDdiFilter, setUserDdiFilter, userDddFilter, setUserDddFilter,
    userMonthFilter, setUserMonthFilter, userDateFilter, setUserDateFilter,
    userSortOrder, setUserSortOrder, userLockedOnly, setUserLockedOnly,
    lockedUsersCount, handleClearUserFilters,
    inviteStatusFilter, setInviteStatusFilter,
    usersPage, setUsersPage, totalUserPages, totalUsersCount, filteredUsers, paginatedUsers,
    invitesPage, setInvitesPage, totalInvitePages, totalInvitesCount, filteredInvites, paginatedInvites,
    PAGE_SIZE, selectedUserIds, setSelectedUserIds, selectableUserIds, isAllUsersSelected,
    toggleSelectAllUsers, toggleSelectUser, selectedInviteIds, setSelectedInviteIds,
    paginatedInviteIds, isAllInvitesSelected, toggleSelectAllInvites, toggleSelectInvite,
    canCreate, addToast,
  };
}
