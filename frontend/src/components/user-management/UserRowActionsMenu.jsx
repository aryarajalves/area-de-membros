import React, { useState, useRef, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';
import {
  Edit2,
  MoreHorizontal,
  KeyRound,
  Unlock,
  Trash2,
  Loader2,
} from 'lucide-react';

/**
 * Menu compacto de ações por linha na tabela de usuários.
 * Mantém apenas "Editar" visível e agrupa as demais ações em um dropdown flutuante
 * renderizado via portal para evitar cortes por overflow da tabela.
 */
export default function UserRowActionsMenu({
  user,
  isSelf,
  isSuperAdmin,
  isLoginLocked,
  isUnlocking,
  handleOpenEdit,
  handleRequestPasswordReset,
  handleUnlockUser,
  handleDeleteUser,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [menuPos, setMenuPos] = useState({ top: null, bottom: null, right: 16 });
  const buttonRef = useRef(null);
  const menuRef = useRef(null);

  const updateMenuPosition = useCallback(() => {
    if (!buttonRef.current) return;
    const rect = buttonRef.current.getBoundingClientRect();
    const right = Math.max(12, window.innerWidth - rect.right);
    const estimatedMenuHeight = 160;
    const openUpwards = window.innerHeight - rect.bottom < estimatedMenuHeight && rect.top > estimatedMenuHeight;

    setMenuPos({
      top: openUpwards ? null : rect.bottom + 6,
      bottom: openUpwards ? window.innerHeight - rect.top + 6 : null,
      right,
    });
  }, []);

  useEffect(() => {
    if (!isOpen) return undefined;

    updateMenuPosition();

    const handleOutsideClick = (event) => {
      if (
        menuRef.current &&
        !menuRef.current.contains(event.target) &&
        buttonRef.current &&
        !buttonRef.current.contains(event.target)
      ) {
        setIsOpen(false);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    };

    const handleScrollOrResize = () => {
      setIsOpen(false);
    };

    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleKeyDown);
    window.addEventListener('resize', handleScrollOrResize);
    window.addEventListener('scroll', handleScrollOrResize, true);

    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('resize', handleScrollOrResize);
      window.removeEventListener('scroll', handleScrollOrResize, true);
    };
  }, [isOpen, updateMenuPosition]);

  if (isSuperAdmin) {
    return (
      <div className="table-actions-group">
        {isLoginLocked && handleUnlockUser ? (
          <button
            type="button"
            onClick={() => handleUnlockUser(user)}
            disabled={isUnlocking}
            className="table-action-btn"
            title="Resetar bloqueio de login por excesso de tentativas"
            data-testid={`unlock-user-btn-${user.id}`}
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
          <span className="text-muted" title="O Super Admin é protegido de edição">
            Protegido
          </span>
        )}
      </div>
    );
  }

  const menuItemBaseStyle = {
    width: '100%',
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    padding: '9px 12px',
    border: 'none',
    background: 'transparent',
    color: '#e2e8f0',
    fontSize: '13px',
    fontWeight: 500,
    textAlign: 'left',
    borderRadius: '8px',
    cursor: 'pointer',
    transition: 'background-color 0.15s ease',
  };

  return (
    <div className="table-actions-group" style={{ justifyContent: 'flex-end' }}>
      <button
        type="button"
        onClick={() => handleOpenEdit(user)}
        className="table-action-btn btn-secondary"
        title="Alterar perfil e dados"
        data-testid={`edit-user-btn-${user.id}`}
      >
        <Edit2 size={13} />
        <span>Editar</span>
      </button>

      <button
        ref={buttonRef}
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="table-action-btn btn-secondary"
        title="Mais opções"
        aria-label={`Mais opções para ${user.name || 'usuário'}`}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        data-testid={`more-actions-btn-${user.id}`}
        style={{
          padding: '6px 8px',
          minWidth: '32px',
          justifyContent: 'center',
        }}
      >
        <MoreHorizontal size={15} />
      </button>

      {isOpen &&
        createPortal(
          <div
            ref={menuRef}
            role="menu"
            data-testid={`more-actions-menu-${user.id}`}
            style={{
              position: 'fixed',
              top: menuPos.top !== null ? `${menuPos.top}px` : undefined,
              bottom: menuPos.bottom !== null ? `${menuPos.bottom}px` : undefined,
              right: `${menuPos.right}px`,
              zIndex: 9999,
              minWidth: '185px',
              padding: '6px',
              borderRadius: '12px',
              backgroundColor: 'rgba(15, 23, 42, 0.98)',
              border: '1px solid rgba(148, 163, 184, 0.22)',
              boxShadow: '0 14px 34px rgba(0, 0, 0, 0.5)',
              backdropFilter: 'blur(12px)',
              display: 'flex',
              flexDirection: 'column',
              gap: '2px',
            }}
          >
            {isLoginLocked && handleUnlockUser && (
              <button
                type="button"
                role="menuitem"
                disabled={isUnlocking}
                data-testid={`unlock-user-btn-${user.id}`}
                onClick={() => {
                  handleUnlockUser(user);
                  setIsOpen(false);
                }}
                style={{
                  ...menuItemBaseStyle,
                  color: '#6ee7b7',
                  opacity: isUnlocking ? 0.65 : 1,
                  cursor: isUnlocking ? 'not-allowed' : 'pointer',
                }}
                onMouseEnter={(e) => {
                  if (!isUnlocking) e.currentTarget.style.backgroundColor = 'rgba(16, 185, 129, 0.14)';
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.backgroundColor = 'transparent';
                }}
              >
                {isUnlocking ? <Loader2 size={14} className="spin" /> : <Unlock size={14} />}
                <span>{isUnlocking ? 'Desbloqueando...' : 'Desbloquear acesso'}</span>
              </button>
            )}

            <button
              type="button"
              role="menuitem"
              data-testid={`reset-pass-btn-${user.id}`}
              onClick={() => {
                setIsOpen(false);
                handleRequestPasswordReset(user);
              }}
              style={menuItemBaseStyle}
              onMouseEnter={(e) => {
                e.currentTarget.style.backgroundColor = 'rgba(148, 163, 184, 0.14)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'transparent';
              }}
            >
              <KeyRound size={14} />
              <span>Redefinir senha</span>
            </button>

            {!isSelf && (
              <>
                <div
                  style={{
                    height: '1px',
                    backgroundColor: 'rgba(148, 163, 184, 0.16)',
                    margin: '4px 6px',
                  }}
                />
                <button
                  type="button"
                  role="menuitem"
                  data-testid={`delete-user-btn-${user.id}`}
                  onClick={() => {
                    setIsOpen(false);
                    handleDeleteUser(user.id, user.name);
                  }}
                  style={{
                    ...menuItemBaseStyle,
                    color: '#f87171',
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.backgroundColor = 'rgba(239, 68, 68, 0.16)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.backgroundColor = 'transparent';
                  }}
                >
                  <Trash2 size={14} />
                  <span>Excluir usuário</span>
                </button>
              </>
            )}
          </div>,
          document.body
        )}
    </div>
  );
}
