import React, { useState, useEffect, useCallback } from 'react';
import { Bookmark, Menu, MessageSquare, Bell } from 'lucide-react';
import FavoritesDropdown from '../favorites/FavoritesDropdown';
import ChatDmModal from '../chat/ChatDmModal';
import NotificationsModal from '../notifications/NotificationsModal';
import OnlineUsersModal from './OnlineUsersModal';
import { OnlineStatusDot } from '../common/OnlineStatusBadge';
import { useTopNavbarSocket } from './useTopNavbarSocket';

export default function TopNavbar({
  user,
  onNavigateTab,
  onOpenMobileMenu,
  onNavigateToItem,
  bgColor = '#090d16',
}) {
  const [isFavoritesOpen, setIsFavoritesOpen] = useState(false);
  const [totalCount, setTotalCount] = useState(0);
  const [isDmOpen, setIsDmOpen] = useState(false);
  const [dmTargetContact, setDmTargetContact] = useState(null);
  const [unreadDmCount, setUnreadDmCount] = useState(0);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [unreadNotifCount, setUnreadNotifCount] = useState(0);
  const [isOnlineModalOpen, setIsOnlineModalOpen] = useState(false);
  const [onlineStats, setOnlineStats] = useState({ total_online: 0, students_online: 0, superadmins_online: 0, admins_online: 0 });
  const [platformName, setPlatformName] = useState(() => localStorage.getItem('platform_name') || 'Área de Membros');

  const isManager = user?.role === 'superadmin' || user?.role === 'admin';

  const fetchOnlineStats = useCallback(async (syncedStats = null) => {
    if (!isManager) return;
    if (syncedStats && typeof syncedStats.total_online === 'number') {
      setOnlineStats(syncedStats);
      return;
    }
    try {
      const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
      if (!token) return;
      const res = await fetch('/api/v1/presence/stats', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const json = await res.json();
        setOnlineStats(json);
      }
    } catch {
      // Silencioso
    }
  }, [isManager]);

  useEffect(() => {
    const handleWhiteLabelUpdated = (e) => {
      if (e?.detail?.platform_name) {
        setPlatformName(e.detail.platform_name);
      }
    };
    window.addEventListener('whitelabel_updated', handleWhiteLabelUpdated);
    return () => {
      window.removeEventListener('whitelabel_updated', handleWhiteLabelUpdated);
    };
  }, []);

  const getAuthToken = () => localStorage.getItem('auth_token') || localStorage.getItem('token');

  const fetchUnreadNotifications = useCallback(async () => {
    const token = getAuthToken();
    if (!token) return;
    try {
      const res = await fetch('/api/v1/chat/notifications/counts', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setUnreadNotifCount(data.total_unread || data.inbox || 0);
      }
    } catch {
      // Silencioso
    }
  }, []);

  const fetchUnreadDms = useCallback(async () => {
    const token = getAuthToken();
    if (!token) return;
    try {
      const res = await fetch('/api/v1/chat/dm/conversations?unread_only=true', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        const total = data.reduce((acc, c) => acc + (c.unread_count || 0), 0);
        setUnreadDmCount(total);
      }
    } catch {
      // Silencioso
    }
  }, []);

  const fetchTotalCount = useCallback(async () => {
    const token = getAuthToken();
    if (!token) return;
    try {
      const res = await fetch('/api/v1/favorites', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const json = await res.json();
        setTotalCount(json.counts?.total || 0);
      }
    } catch {
      // Silencioso
    }
  }, []);

  // Conexão em tempo real via WebSocket para os badges da barra superior
  useTopNavbarSocket({
    user,
    onFavoritesUpdated: fetchTotalCount,
    onDmUpdated: fetchUnreadDms,
    onNotificationsUpdated: fetchUnreadNotifications,
  });

  useEffect(() => {
    fetchTotalCount();
    fetchUnreadDms();
    fetchUnreadNotifications();
    fetchOnlineStats();
    const handleUpdate = () => {
      fetchTotalCount();
      fetchUnreadDms();
      fetchUnreadNotifications();
      fetchOnlineStats();
    };
    window.addEventListener('favorites_updated', handleUpdate);
    window.addEventListener('dm_updated', handleUpdate);
    window.addEventListener('notifications_updated', handleUpdate);

    const handleOpenDirectMessage = (e) => {
      const contact = e?.detail?.contact;
      if (contact) {
        setDmTargetContact(contact);
        setIsDmOpen(true);
      }
    };
    window.addEventListener('open_direct_message', handleOpenDirectMessage);

    // Polling de contingência em background (a cada 30s) caso o WebSocket seja interrompido
    const intervalId = setInterval(() => {
      fetchUnreadNotifications();
      fetchUnreadDms();
      fetchTotalCount();
      fetchOnlineStats();
    }, 30000);

    return () => {
      window.removeEventListener('favorites_updated', handleUpdate);
      window.removeEventListener('dm_updated', handleUpdate);
      window.removeEventListener('notifications_updated', handleUpdate);
      window.removeEventListener('open_direct_message', handleOpenDirectMessage);
      clearInterval(intervalId);
    };
  }, [fetchTotalCount, fetchUnreadDms, fetchUnreadNotifications, fetchOnlineStats]);


  const handleNavigateFromFavorites = (type, item) => {
    setIsFavoritesOpen(false);
    if (onNavigateToItem) {
      onNavigateToItem(type, item);
      return;
    }

    if (type === 'duvidas') {
      if (onNavigateTab) onNavigateTab('support');
      setTimeout(() => {
        window.dispatchEvent(new CustomEvent('open_support_topic', { detail: { topicId: item.id } }));
      }, 100);
    } else if (type === 'comentarios') {
      if (onNavigateTab) onNavigateTab('courses');
      setTimeout(() => {
        window.dispatchEvent(
          new CustomEvent('open_course_lesson', {
            detail: {
              courseId: item.course_id,
              moduleId: item.module_id,
              lessonId: item.lesson_id,
              commentId: item.id,
              activeTab: 'comments',
            },
          })
        );
      }, 100);
    } else if (type === 'aulas') {
      if (onNavigateTab) onNavigateTab('courses');
      setTimeout(() => {
        window.dispatchEvent(
          new CustomEvent('open_course_lesson', {
            detail: {
              courseId: item.course_id,
              moduleId: item.module_id,
              lessonId: item.id || item.lesson_id,
            },
          })
        );
      }, 100);
    } else if (type === 'mensagens') {
      if (item.channel_type === 'dm') {
        setDmTargetContact(item.other_user || item.recipient || item.author);
        setIsDmOpen(true);
      } else {
        if (onNavigateTab) onNavigateTab('chat');
        setTimeout(() => {
          window.dispatchEvent(
            new CustomEvent('jump_to_chat_message', {
              detail: {
                messageId: item.id,
                channelType: item.channel_type,
                courseId: item.course_id,
              },
            })
          );
        }, 120);
      }
    }
  };

  return (
    <header
      className="global-top-navbar mobile-header kiwify-top-navbar"
      data-testid="mobile-header"
      style={{
        width: '100%',
        maxWidth: '100%',
        boxSizing: 'border-box',
        height: '58px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: '8px',
        padding: '0 24px',
        backgroundColor: 'rgba(11, 14, 20, 0.85)',
        backdropFilter: 'blur(12px)',
        borderBottom: '1px solid rgba(255, 255, 255, 0.07)',
        zIndex: isFavoritesOpen ? 999999 : 1000,
        position: 'sticky',
        top: 0,
        flexShrink: 0,
      }}
    >
      {/* Lado Esquerdo: Menu Mobile ou Título */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, flex: 1 }}>
        {onOpenMobileMenu && (
          <button
            type="button"
            onClick={onOpenMobileMenu}
            className="mobile-menu-btn"
            data-testid="mobile-menu-toggle-btn"
            aria-label="Abrir menu lateral"
            style={{ background: 'none', border: 'none', color: '#94a3b8', cursor: 'pointer', padding: '6px', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}
          >
            <Menu size={20} />
          </button>
        )}
        <div className="mobile-header-brand" style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0, overflow: 'hidden' }}>
          <span
            style={{ fontSize: '0.875rem', fontWeight: 600, color: '#f1f5f9', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}
            data-testid="topnavbar-brand-name"
          >
            {platformName || 'Área de Membros'}
          </span>
        </div>
      </div>

      {/* Lado Direito: Botão Favoritos, Dropdown e Avatar */}
      <div className="topbar-right-group" style={{ display: 'flex', alignItems: 'center', gap: '14px', position: 'relative', flexShrink: 0 }}>
        {isManager && (
          <button
            type="button"
            onClick={() => setIsOnlineModalOpen(true)}
            data-testid="navbar-online-pill"
            title={`${onlineStats.students_online || 0} aluno(s) e ${(onlineStats.superadmins_online || 0) + (onlineStats.admins_online || 0)} equipe online agora — Clique para ver quem está online`}
            style={{
              display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '6px 11px',
              borderRadius: '20px', backgroundColor: 'rgba(16, 185, 129, 0.12)',
              border: '1px solid rgba(16, 185, 129, 0.35)', color: '#34d399',
              fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer', userSelect: 'none',
              whiteSpace: 'nowrap', flexShrink: 0,
            }}
          >
            <span style={{ width: '7px', height: '7px', borderRadius: '50%', backgroundColor: '#10b981', boxShadow: '0 0 6px #10b981', flexShrink: 0 }} />
            <span>{onlineStats.total_online || 0} online</span>
          </button>
        )}

        <button
          type="button"
          onClick={() => setIsFavoritesOpen((prev) => !prev)}
          data-testid="global-favorites-btn"
          title="Favoritos"
          className="topbar-action-btn"
          style={{
            position: 'relative',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            padding: '7px 12px',
            borderRadius: '10px',
            backgroundColor: isFavoritesOpen ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.05)',
            border: isFavoritesOpen ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
            color: isFavoritesOpen ? '#38bdf8' : '#e2e8f0',
            fontSize: '0.8125rem',
            fontWeight: 600,
            cursor: 'pointer',
            transition: 'all 0.15s ease',
          }}
        >
          <Bookmark size={16} fill={isFavoritesOpen || totalCount > 0 ? '#38bdf8' : 'none'} color="#38bdf8" />
          <span className="topbar-btn-text">Favoritos</span>

          {totalCount > 0 && (
            <span
              data-testid="navbar-favorites-badge"
              style={{
                fontSize: '0.6875rem',
                fontWeight: 700,
                padding: '1px 6px',
                borderRadius: '9999px',
                backgroundColor: '#0284c7',
                color: '#ffffff',
                marginLeft: '2px',
              }}
            >
              {totalCount}
            </span>
          )}
        </button>

        {/* Dropdown de Favoritos */}
        <FavoritesDropdown
          isOpen={isFavoritesOpen}
          onClose={() => setIsFavoritesOpen(false)}
          onNavigate={handleNavigateFromFavorites}
        />

        {/* Botão de DMs (Mensagens Diretas) */}
        <button
          type="button"
          onClick={() => setIsDmOpen(true)}
          data-testid="global-dm-btn"
          title="Mensagens Diretas (DMs)"
          className="topbar-action-btn"
          style={{
            position: 'relative',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            padding: '7px 12px',
            borderRadius: '10px',
            backgroundColor: isDmOpen ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.05)',
            border: isDmOpen ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
            color: isDmOpen ? '#38bdf8' : '#e2e8f0',
            fontSize: '0.8125rem',
            fontWeight: 600,
            cursor: 'pointer',
            transition: 'all 0.15s ease',
          }}
        >
          <MessageSquare size={16} color="#38bdf8" />
          <span className="topbar-btn-text">DMs</span>

          {unreadDmCount > 0 && (
            <span
              data-testid="navbar-dm-badge"
              style={{
                fontSize: '0.6875rem',
                fontWeight: 700,
                padding: '1px 6px',
                borderRadius: '9999px',
                backgroundColor: '#ef4444',
                color: '#ffffff',
                marginLeft: '2px',
              }}
            >
              {unreadDmCount}
            </span>
          )}
        </button>

        {/* Botão de Notificações (Sininho) */}
        <button
          type="button"
          onClick={() => setIsNotificationsOpen(true)}
          data-testid="global-notifications-btn"
          title="Notificações (Menções e Threads)"
          style={{
            position: 'relative',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '7px 10px',
            borderRadius: '10px',
            backgroundColor: isNotificationsOpen ? 'rgba(56, 189, 248, 0.2)' : 'rgba(255, 255, 255, 0.05)',
            border: isNotificationsOpen ? '1px solid rgba(56, 189, 248, 0.5)' : '1px solid rgba(255, 255, 255, 0.1)',
            color: isNotificationsOpen ? '#38bdf8' : '#e2e8f0',
            cursor: 'pointer',
            transition: 'all 0.15s ease',
          }}
        >
          <Bell size={17} color={isNotificationsOpen || unreadNotifCount > 0 ? '#38bdf8' : '#e2e8f0'} />

          {unreadNotifCount > 0 && (
            <span
              data-testid="navbar-notifications-badge"
              style={{
                position: 'absolute',
                top: '-4px',
                right: '-4px',
                fontSize: '0.625rem',
                fontWeight: 700,
                padding: '1px 5px',
                borderRadius: '9999px',
                backgroundColor: '#f97316',
                color: '#ffffff',
                border: '2px solid #090d16',
              }}
            >
              {unreadNotifCount > 99 ? '99+' : unreadNotifCount}
            </span>
          )}
        </button>

        {/* Modal de Notificações */}
        <NotificationsModal
          isOpen={isNotificationsOpen}
          onClose={() => {
            setIsNotificationsOpen(false);
            fetchUnreadNotifications();
          }}
          onNavigateToMessage={(item) => {
            setIsNotificationsOpen(false);
            if (onNavigateTab) {
              onNavigateTab('chat');
            }
          }}
        />

        {/* Modal de DMs / Inbox */}
        <ChatDmModal
          isOpen={isDmOpen}
          targetContact={dmTargetContact}
          onClose={() => { setIsDmOpen(false); setDmTargetContact(null); fetchUnreadDms(); }}
          currentUser={user}
        />

        {isManager && (
          <OnlineUsersModal
            isOpen={isOnlineModalOpen}
            onClose={() => setIsOnlineModalOpen(false)}
            onStatsSynced={fetchOnlineStats}
            onStartDm={(contact) => {
              setIsOnlineModalOpen(false);
              setDmTargetContact(contact);
              setIsDmOpen(true);
            }}
          />
        )}

        {/* Avatar do Usuário */}
        <div style={{ position: 'relative', width: '32px', height: '32px', flexShrink: 0 }}>
          <div
            data-testid="mobile-header-avatar"
            style={{
              width: '32px',
              height: '32px',
              borderRadius: '50%',
              backgroundColor: 'rgba(56, 189, 248, 0.15)',
              border: '1px solid rgba(56, 189, 248, 0.3)',
              color: '#38bdf8',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '0.75rem',
              fontWeight: 700,
              overflow: 'hidden',
              flexShrink: 0,
            }}
          >
            {user?.avatar_url ? (
              <img src={user.avatar_url} alt={user.name || 'Avatar'} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
            ) : (
              (user?.name || 'U').charAt(0).toUpperCase()
            )}
          </div>
          <OnlineStatusDot isOnline={true} size={9} />
        </div>
      </div>
    </header>
  );
}
