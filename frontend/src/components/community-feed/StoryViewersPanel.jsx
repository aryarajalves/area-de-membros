import React from 'react';
import { X, Loader2, ChevronLeft, ChevronRight } from 'lucide-react';

/** Painel de visualizadores de um Story com suporte a paginação real no servidor. */
export default function StoryViewersPanel({
  isOpen,
  viewers = [],
  total = 0,
  page = 1,
  totalPages = 1,
  isLoading = false,
  onPageChange,
  onClose,
}) {
  if (!isOpen) return null;

  return (
    <div className="story-viewers-panel" data-testid="story-viewers-panel">
      <div className="story-viewers-header">
        <span className="story-viewers-title">Visualizadores ({total || viewers.length})</span>
        <button
          type="button"
          onClick={onClose}
          style={{ background: 'none', border: 'none', color: '#fff', cursor: 'pointer' }}
          data-testid="story-viewers-close-btn"
        >
          <X size={18} />
        </button>
      </div>

      {isLoading ? (
        <div style={{ padding: '20px', textAlign: 'center', color: '#94a3b8' }}>
          <Loader2 size={20} className="feed-spinner" />
        </div>
      ) : viewers.length === 0 ? (
        <div style={{ padding: '20px', textAlign: 'center', color: '#94a3b8', fontSize: '0.85rem' }}>
          Nenhuma visualização registrada ainda.
        </div>
      ) : (
        <>
          <div className="story-viewers-list">
            {viewers.map((v) => (
              <div key={v.id} className="story-viewer-item">
                <div className="story-viewer-avatar">
                  {v.avatar_url ? (
                    <img src={v.avatar_url} alt={v.name} />
                  ) : (
                    <div style={{ width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#38bdf8', fontWeight: 700 }}>
                      {v.name?.charAt(0).toUpperCase()}
                    </div>
                  )}
                </div>
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  <span className="story-viewer-name">{v.name}</span>
                  <span style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                    {new Date(v.viewed_at).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}
                  </span>
                </div>
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '10px 14px',
                borderTop: '1px solid rgba(255, 255, 255, 0.1)',
                fontSize: '0.76rem',
                color: '#cbd5e1',
              }}
              data-testid="story-viewers-pagination"
            >
              <span>Página {page} de {totalPages}</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <button
                  type="button"
                  disabled={page <= 1 || isLoading}
                  onClick={() => onPageChange(Math.max(1, page - 1))}
                  data-testid="story-viewers-prev-btn"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '4px 8px', borderRadius: '6px', border: '1px solid rgba(255, 255, 255, 0.2)', background: 'transparent', color: '#fff', cursor: page <= 1 ? 'not-allowed' : 'pointer', opacity: page <= 1 ? 0.45 : 1 }}
                >
                  <ChevronLeft size={13} /> Anterior
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages || isLoading}
                  onClick={() => onPageChange(Math.min(totalPages, page + 1))}
                  data-testid="story-viewers-next-btn"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '4px 8px', borderRadius: '6px', border: '1px solid rgba(255, 255, 255, 0.2)', background: 'transparent', color: '#fff', cursor: page >= totalPages ? 'not-allowed' : 'pointer', opacity: page >= totalPages ? 0.45 : 1 }}
                >
                  Próxima <ChevronRight size={13} />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
