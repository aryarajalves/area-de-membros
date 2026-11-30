export async function fetchBackupDashboardStatsApi(token) {
  const res = await fetch('/api/v1/backups/dashboard-stats', {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  return res.json();
}

export async function fetchBackupsListPageApi({ page = 1, limit = 20, backupType = 'all', token }) {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
  });
  if (backupType && backupType !== 'all') {
    params.set('backup_type', backupType);
  }
  const res = await fetch(`/api/v1/backups/list?${params.toString()}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  const data = await res.json();
  if (Array.isArray(data)) {
    return { isServerPaginated: false, items: data, total: data.length, total_pages: 1 };
  }
  return {
    isServerPaginated: true,
    items: data.items || [],
    total: data.total ?? 0,
    total_pages: data.total_pages ?? 1,
  };
}

export async function fetchBackupScheduleApi(token) {
  const res = await fetch('/api/v1/backups/schedule', {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  return res.json();
}

export async function triggerManualBackupApi(customName, token) {
  const res = await fetch('/api/v1/backups/manual', {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ custom_name: customName || null }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'Erro ao gerar backup manual.');
  return data;
}

export async function saveBackupScheduleApi(scheduleConfig, token) {
  const res = await fetch('/api/v1/backups/schedule', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(scheduleConfig),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'Erro ao salvar agendamento.');
  return data;
}
