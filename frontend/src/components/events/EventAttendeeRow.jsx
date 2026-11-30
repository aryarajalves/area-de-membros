import React from 'react';
import { CheckCircle2, Mail, Phone } from 'lucide-react';
import { formatBrasiliaDate } from './googleCalendarHelper';

function getInitials(name = '') {
  const parts = String(name).trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'U';
  if (parts.length === 1) return parts[0].substring(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function EventAttendeeRow({ attendee }) {
  const att = attendee;
  const isStaff = att.role === 'superadmin' || att.role === 'admin';

  return (
    <div
      data-testid={`event-attendee-item-${att.user_id}`}
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '10px',
        padding: '12px 14px',
        borderRadius: '11px',
        backgroundColor: 'rgba(30, 41, 59, 0.45)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0, flex: '1 1 200px' }}>
        {att.avatar_url ? (
          <img
            src={att.avatar_url}
            alt={att.name}
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '50%',
              objectFit: 'cover',
              flexShrink: 0,
            }}
          />
        ) : (
          <div
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '50%',
              backgroundColor: '#0284c7',
              color: '#fff',
              fontWeight: 700,
              fontSize: '13px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            {getInitials(att.name)}
          </div>
        )}

        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <span
              style={{
                fontSize: '14px',
                fontWeight: 600,
                color: '#f8fafc',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {att.name}
            </span>
            <span
              style={{
                fontSize: '10px',
                fontWeight: 700,
                padding: '1px 6px',
                borderRadius: '4px',
                backgroundColor: isStaff ? 'rgba(56, 189, 248, 0.15)' : 'rgba(16, 185, 129, 0.15)',
                color: isStaff ? '#38bdf8' : '#34d399',
                border: isStaff ? '1px solid rgba(56, 189, 248, 0.35)' : '1px solid rgba(16, 185, 129, 0.35)',
              }}
            >
              {att.role === 'superadmin' ? 'Super Admin' : att.role === 'admin' ? 'Admin' : 'Aluno'}
            </span>
          </div>

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '12px',
              flexWrap: 'wrap',
              marginTop: '3px',
              fontSize: '12px',
              color: '#94a3b8',
            }}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', minWidth: 0, maxWidth: '100%', overflowWrap: 'anywhere', wordBreak: 'break-word' }}>
              <Mail size={11} color="#64748b" style={{ flexShrink: 0 }} />
              <span>{att.email}</span>
            </span>
            {att.phone && (
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', whiteSpace: 'nowrap' }}>
                <Phone size={11} color="#64748b" style={{ flexShrink: 0 }} />
                <span>{att.phone}</span>
              </span>
            )}
          </div>
        </div>
      </div>

      {att.confirmed_at && (
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-end',
            flexShrink: 0,
            marginLeft: 'auto',
            fontSize: '11px',
            color: '#64748b',
          }}
        >
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              color: '#34d399',
              fontWeight: 600,
            }}
          >
            <CheckCircle2 size={12} /> Confirmado
          </span>
          <span>{formatBrasiliaDate(att.confirmed_at)}</span>
        </div>
      )}
    </div>
  );
}
