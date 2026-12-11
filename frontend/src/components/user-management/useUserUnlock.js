import { useState, useCallback } from 'react';
import { unlockUserAccountApi } from './userManagementApi';

export function useUserUnlock({ addToast, fetchUsers }) {
  const [unlockingUserId, setUnlockingUserId] = useState(null);

  const handleUnlockUser = useCallback(async (user) => {
    if (!user?.id) return;
    setUnlockingUserId(user.id);
    try {
      const data = await unlockUserAccountApi(user.id, localStorage.getItem('auth_token'));
      addToast(data.message || `Bloqueio de login de ${user.name} removido com sucesso!`, 'success');
      if (fetchUsers) {
        await fetchUsers();
      }
    } catch (err) {
      addToast(err.message || 'Erro ao desbloquear conta do usuário.', 'error');
    } finally {
      setUnlockingUserId(null);
    }
  }, [addToast, fetchUsers]);

  return {
    unlockingUserId,
    handleUnlockUser,
  };
}
