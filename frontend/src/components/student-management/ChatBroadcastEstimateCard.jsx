import React, { useState } from 'react';
import { Clock, RefreshCw, Users, ChevronDown } from 'lucide-react';

export default function ChatBroadcastEstimateCard({ estimate, estimating }) {
  const [showList, setShowList] = useState(false);
  const sampleStudents = Array.isArray(estimate?.sample_students) ? estimate.sample_students : [];

  const formatEstimatedTime = (seconds) => {
    if (!seconds || seconds <= 0) return '0 segundos';
    if (seconds < 60) return `~${seconds} segundos`;
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return secs > 0 ? `~${mins} min ${secs} seg` : `~${mins} minutos`;
  };

  return (
    <div
      style={{
        backgroundColor: 'rgba(139, 92, 246, 0.08)',
        border: '1px solid rgba(139, 92, 246, 0.25)',
        borderRadius: '12px',
        padding: '14px 18px',
        display: 'flex',
        flexDirection: 'column',
        gap: '12px',
      }}
      data-testid="broadcast-estimate-card"
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '8px',
              backgroundColor: 'rgba(139, 92, 246, 0.15)',
              color: '#a78bfa',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Clock size={19} />
          </div>
          <div>
            <div style={{ fontSize: '0.82rem', color: '#cbd5e1' }}>
              Destinatários Calculados:
            </div>
            <div style={{ fontSize: '1.15rem', fontWeight: 700, color: '#ffffff' }}>
              {estimating ? (
                <RefreshCw size={16} className="spin" style={{ display: 'inline' }} />
              ) : (
                `${estimate.total_recipients} ${estimate.total_recipients === 1 ? 'aluno' : 'alunos'}`
              )}
            </div>
          </div>
        </div>

        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '0.78rem', color: '#94a3b8' }}>
            Intervalo: <strong>1s por mensagem</strong>
          </div>
          <div style={{ fontSize: '0.86rem', fontWeight: 600, color: '#c4b5fd' }}>
            Duração estimada: {formatEstimatedTime(estimate.estimated_duration_seconds)}
          </div>
        </div>
      </div>

      {!estimating && sampleStudents.length > 0 && (
        <div style={{ borderTop: '1px solid rgba(139, 92, 246, 0.2)', paddingTop: '10px' }}>
          <button
            type="button"
            onClick={() => setShowList((prev) => !prev)}
            data-testid="broadcast-toggle-recipients-btn"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '5px 10px',
              borderRadius: '7px',
              border: '1px solid rgba(167, 139, 250, 0.35)',
              backgroundColor: 'rgba(139, 92, 246, 0.12)',
              color: '#ddd6fe',
              fontSize: '0.8rem',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <Users size={13} />
            <span>
              {showList ? 'Ocultar destinatários' : `Ver quem vai receber (${sampleStudents.length})`}
            </span>
            <ChevronDown size={13} style={{ transform: showList ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s ease' }} />
          </button>

          {showList && (
            <div
              data-testid="broadcast-recipients-preview-list"
              style={{
                marginTop: '10px',
                maxHeight: '190px',
                overflowY: 'auto',
                display: 'flex',
                flexDirection: 'column',
                gap: '6px',
                paddingRight: '4px',
              }}
            >
              {sampleStudents.map((s) => (
                <div
                  key={s.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '10px',
                    padding: '6px 10px',
                    borderRadius: '8px',
                    backgroundColor: 'rgba(15, 23, 42, 0.55)',
                    border: '1px solid rgba(255, 255, 255, 0.06)',
                    fontSize: '0.82rem',
                  }}
                >
                  <div style={{ minWidth: 0 }}>
                    <div style={{ color: '#f8fafc', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {s.name || 'Sem nome'}
                    </div>
                    <div style={{ color: '#94a3b8', fontSize: '0.75rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {s.email}
                    </div>
                  </div>
                  {s.role && s.role !== 'aluno' && (
                    <span style={{ fontSize: '0.68rem', fontWeight: 700, padding: '2px 7px', borderRadius: '999px', backgroundColor: 'rgba(56, 189, 248, 0.15)', color: '#38bdf8', flexShrink: 0 }}>
                      {s.role}
                    </span>
                  )}
                </div>
              ))}
              {estimate.total_recipients > sampleStudents.length && (
                <div style={{ textAlign: 'center', fontSize: '0.75rem', color: '#94a3b8', padding: '4px 0' }}>
                  Exibindo os primeiros {sampleStudents.length} de {estimate.total_recipients} destinatários.
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
