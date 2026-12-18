import React, { useState, useEffect, useCallback, useRef } from 'react';
import { createPortal } from 'react-dom';
import { Users, Search, Loader2, RefreshCw } from 'lucide-react';
import HistoryPaginationBar from '../common/HistoryPaginationBar';
import OnlineUserRow from './OnlineUserRow';

const ONLINE_USERS_PER_PAGE = 10;

export default function OnlineUsersModal({ isOpen, onClose, onStartDm, onStatsSynced }) {
  const [users, setUsers] = useState([]);
  const [serverMeta, setServerMeta] = useState({
    paginated: null,
    total: 0,
    totalPages: 1,
    summary: { total_online: 0, superadmins_online: 0, admins_online: 0, students_online: 0 },
  });
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('all'); // 'all' | 'aluno' | 'team'
  const [currentPage, setCurrentPage] = useState(1);
  const paginatedRef = useRef(null);
  const onStatsSyncedRef = useRef(onStatsSynced);
  onStatsSyncedRef.current = onStatsSynced;

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 250);
    return () => clearTimeout(t);
  }, [search]);

  const fetchOnlineUsers = useCallback(async (forceRefresh = false) => {
    if (!forceRefresh && paginatedRef.current === false) return;
    setLoading(true);
    try {
      const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
      const params = new URLSearchParams({
        page: String(currentPage),
        limit: String(ONLINE_USERS_PER_PAGE),
        role: roleFilter,
      });
      if (debouncedSearch.trim()) {
        params.set('search', debouncedSearch.trim());
      }
      const res = await fetch(`/api/v1/presence/online-users?${params.toString()}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data)) {
          const computedSummary = {
            total_online: data.length,
            superadmins_online: data.filter((u) => u.role === 'superadmin').length,
            admins_online: data.filter((u) => u.role === 'admin').length,
            students_online: data.filter((u) => u.role === 'aluno' || u.role === 'user').length,
          };
          paginatedRef.current = false;
          setUsers(data);
          setServerMeta({
            paginated: false,
            total: data.length,
            totalPages: 1,
            summary: computedSummary,
          });
          if (onStatsSyncedRef.current) onStatsSyncedRef.current(computedSummary);
        } else {
          const summary = data.summary || {
            total_online: data.total ?? 0,
            superadmins_online: 0,
            admins_online: 0,
            students_online: 0,
          };
          paginatedRef.current = true;
          setUsers(data.items || []);
          setServerMeta({
            paginated: true,
            total: data.total ?? 0,
            totalPages: data.total_pages ?? 1,
            summary,
          });
          if (onStatsSyncedRef.current) onStatsSyncedRef.current(summary);
        }
      }
    } catch {
      // Silencioso
    } finally {
      setLoading(false);
    }
  }, [currentPage, roleFilter, debouncedSearch]);

  useEffect(() => {
    if (!isOpen) {
      paginatedRef.current = null;
      setServerMeta((prev) => ({ ...prev, paginated: null }));
      setUsers([]);
      setSearch('');
      setDebouncedSearch('');
      setRoleFilter('all');
      setCurrentPage(1);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    fetchOnlineUsers();
  }, [isOpen, fetchOnlineUsers]);

  if (!isOpen) return null;

  const filteredUsers = serverMeta.paginated
    ? users
    : users.filter((u) => {
        if (roleFilter === 'aluno' && u.role !== 'aluno') return false;
        if (roleFilter === 'team' && !['admin', 'superadmin'].includes(u.role)) return false;
        if (search.trim()) {
          const term = search.trim().toLowerCase();
          return (u.name || '').toLowerCase().includes(term) || (u.email || '').toLowerCase().includes(term);
        }
        return true;
      });

  const totalCount = serverMeta.paginated ? serverMeta.total : filteredUsers.length;
  const totalPages = serverMeta.paginated
    ? serverMeta.totalPages
    : Math.max(1, Math.ceil(filteredUsers.length / ONLINE_USERS_PER_PAGE));
  const safePage = Math.min(currentPage, totalPages);
  const paginatedUsers = serverMeta.paginated
    ? filteredUsers
    : filteredUsers.slice(
        (safePage - 1) * ONLINE_USERS_PER_PAGE,
        safePage * ONLINE_USERS_PER_PAGE
      );

  const totalOnlineAll = serverMeta.paginated ? serverMeta.summary.total_online : users.length;
  const studentsCount = serverMeta.paginated
    ? serverMeta.summary.students_online
    : users.filter((u) => u.role === 'aluno').length;
  const teamCount = serverMeta.paginated
    ? (serverMeta.summary.admins_online + serverMeta.summary.superadmins_online)
    : users.filter((u) => ['admin', 'superadmin'].includes(u.role)).length;

  const modalContent = (
    <div
      data-testid="online-users-modal"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.78)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 999999,
        padding: '16px',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '560px',
          maxHeight: '86vh',
          backgroundColor: '#0f172a',
          border: '1px solid rgba(16, 185, 129, 0.3)',
          borderRadius: '16px',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.75)',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Cabeçalho */}
        <div
          style={{
            padding: '18px 22px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            backgroundColor: 'rgba(30, 41, 59, 0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '12px',
            flexShrink: 0,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 }}>
            <div
              style={{
                width: '40px',
                height: '40px',
                borderRadius: '10px',
                backgroundColor: 'rgba(16, 185, 129, 0.15)',
                border: '1px solid rgba(16, 185, 129, 0.35)',
                color: '#34d399',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Users size={20} />
            </div>
            <div style={{ minWidth: 0 }}>
              <h2 style={{ fontSize: '17px', fontWeight: 700, color: '#f8fafc', margin: 0 }}>
                Contatos Online Agora
              </h2>
              <p style={{ fontSize: '12.5px', color: '#94a3b8', margin: '2px 0 0 0' }}>
                {studentsCount} {studentsCount === 1 ? 'aluno' : 'alunos'} e {teamCount} da equipe conectados
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => fetchOnlineUsers(true)}
            disabled={loading}
            title="Atualizar lista"
            data-testid="refresh-online-users-btn"
            style={{
              padding: '7px 10px',
              borderRadius: '8px',
              border: '1px solid rgba(255, 255, 255, 0.12)',
              backgroundColor: 'rgba(15, 23, 42, 0.7)',
              color: '#94a3b8',
              cursor: loading ? 'wait' : 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <RefreshCw size={15} className={loading ? 'spin-animation' : ''} />
          </button>
        </div>

        {/* Busca e Filtros de Perfil */}
        <div
          style={{
            padding: '14px 22px 10px',
            borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
            flexShrink: 0,
          }}
        >
          <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
            <Search size={15} color="#64748b" style={{ position: 'absolute', left: '12px', pointerEvents: 'none' }} />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setCurrentPage(1);
              }}
              placeholder="Buscar contato online por nome ou e-mail..."
              data-testid="search-online-users-input"
              style={{
                width: '100%',
                padding: '9px 12px 9px 36px',
                borderRadius: '10px',
                backgroundColor: 'rgba(15, 23, 42, 0.85)',
                border: '1px solid rgba(255, 255, 255, 0.12)',
                color: '#f8fafc',
                fontSize: '13px',
                outline: 'none',
              }}
            />
          </div>

          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {[
              { id: 'all', label: `Todos (${totalOnlineAll})` },
              { id: 'aluno', label: `Alunos (${studentsCount})` },
              { id: 'team', label: `Equipe (${teamCount})` },
            ].map((tab) => {
              const active = roleFilter === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => {
                    setRoleFilter(tab.id);
                    setCurrentPage(1);
                  }}
                  data-testid={`online-role-filter-${tab.id}`}
                  style={{
                    padding: '5px 12px',
                    borderRadius: '999px',
                    fontSize: '12px',
                    fontWeight: 600,
                    cursor: 'pointer',
                    border: active ? '1px solid rgba(16, 185, 129, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
                    backgroundColor: active ? 'rgba(16, 185, 129, 0.16)' : 'rgba(15, 23, 42, 0.6)',
                    color: active ? '#34d399' : '#94a3b8',
                  }}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        {/* Lista de Contatos */}
        <div
          style={{
            padding: '16px 22px',
            overflowY: 'auto',
            flex: 1,
            minHeight: 0,
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
          }}
        >
          {loading && users.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '36px 0', color: '#94a3b8' }}>
              <Loader2 size={28} className="spin-animation" style={{ margin: '0 auto 10px' }} />
              <p style={{ fontSize: '13.5px', margin: 0 }}>Verificando quem está online...</p>
            </div>
          ) : filteredUsers.length === 0 ? (
            <div
              data-testid="empty-online-users"
              style={{
                textAlign: 'center',
                padding: '36px 16px',
                backgroundColor: 'rgba(30, 41, 59, 0.3)',
                borderRadius: '12px',
                border: '1px dashed rgba(255, 255, 255, 0.1)',
                color: '#94a3b8',
              }}
            >
              <Users size={34} color="#64748b" style={{ margin: '0 auto 10px' }} />
              <p style={{ fontSize: '14px', fontWeight: 600, color: '#e2e8f0', margin: '0 0 4px 0' }}>
                {search.trim() ? 'Nenhum contato online encontrado nesta busca' : 'Nenhum contato online neste filtro'}
              </p>
            </div>
          ) : (
            paginatedUsers.map((u) => (
              <OnlineUserRow key={u.id} user={u} onStartDm={onStartDm} />
            ))
          )}
        </div>

        {!loading && totalCount > ONLINE_USERS_PER_PAGE && (
          <div style={{ padding: '0 22px 10px', flexShrink: 0 }}>
            <HistoryPaginationBar
              currentPage={safePage}
              totalItems={totalCount}
              pageSize={ONLINE_USERS_PER_PAGE}
              onPageChange={setCurrentPage}
              itemName="contatos"
              testIdPrefix="online-users"
            />
          </div>
        )}

        {/* Rodapé com Único Botão de Fechar */}
        <div
          style={{
            padding: '14px 22px',
            borderTop: '1px solid rgba(255, 255, 255, 0.08)',
            backgroundColor: 'rgba(15, 23, 42, 0.9)',
            display: 'flex',
            justifyContent: 'flex-end',
            flexShrink: 0,
          }}
        >
          <button
            type="button"
            onClick={onClose}
            data-testid="close-online-users-modal-btn"
            style={{
              padding: '9px 20px',
              borderRadius: '8px',
              border: '1px solid rgba(255, 255, 255, 0.15)',
              backgroundColor: 'rgba(30, 41, 59, 0.8)',
              color: '#f8fafc',
              fontSize: '13.5px',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Fechar
          </button>
        </div>
      </div>
    </div>
  );

  return typeof document !== 'undefined' ? createPortal(modalContent, document.body) : modalContent;
}
