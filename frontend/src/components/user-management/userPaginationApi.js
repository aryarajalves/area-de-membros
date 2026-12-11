export async function fetchUsersPageApi({
  page = 1,
  limit = 20,
  search = '',
  role = 'all',
  ddi = 'all',
  ddd = '',
  month = 'all',
  date = '',
  sort = 'newest',
  lockedOnly = false,
  token,
}) {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
    sort: sort || 'newest',
  });
  if (search && search.trim()) params.set('search', search.trim());
  if (role && role !== 'all') params.set('role', role);
  if (ddi && ddi !== 'all') params.set('ddi', ddi);
  if (ddd && ddd.trim()) params.set('ddd', ddd.trim());
  if (month && month !== 'all') params.set('month', String(month));
  if (date && date.trim()) params.set('date', date.trim());
  if (lockedOnly) params.set('locked_only', 'true');

  const res = await fetch(`/api/v1/auth/users?${params.toString()}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  const data = await res.json();
  if (Array.isArray(data)) {
    const lockedCount = data.filter((u) => u?.is_login_locked).length;
    return {
      isServerPaginated: false,
      items: data,
      total: data.length,
      total_pages: 1,
      locked_count: lockedCount,
    };
  }
  return {
    isServerPaginated: true,
    items: data.items || [],
    total: data.total ?? 0,
    total_pages: data.total_pages ?? 1,
    locked_count: data.locked_count ?? 0,
  };
}

export async function fetchInvitesPageApi({
  page = 1,
  limit = 20,
  status = 'all',
  token,
}) {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
  });
  if (status && status !== 'all') params.set('status', status);

  const res = await fetch(`/api/v1/auth/invites?${params.toString()}`, {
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
