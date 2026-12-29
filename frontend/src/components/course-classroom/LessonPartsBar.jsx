import React from 'react';
import { Layers, PlayCircle, Clock, Globe, CheckCircle2, ArrowRight } from 'lucide-react';

const LANG_FLAGS = {
  pt: '🇧🇷', en: '🇺🇸', es: '🇪🇸', fr: '🇫🇷', de: '🇩🇪', it: '🇮🇹', other: '🌐'
};

/**
 * Barra unificada no topo do Player:
 * - À esquerda: Partes da Aula (Parte 1, Parte 2, Parte 3...) com progresso individual e avanço rápido
 * - À direita: Seletor de Idioma (quando houver mais de 1 idioma cadastrado)
 */
export default function LessonPartsBar({
  videos = [],
  activeIndex = 0,
  onSelectPart,
  languages = [],
  selectedLang = 'pt',
  onSelectLang,
  isLightBg = false,
  completedVideoIds = [],
  progressPct = 0,
  hasNextPart = false,
  onGoToNextPart = null
}) {
  const hasMultipleParts = Array.isArray(videos) && videos.length > 1;
  const hasMultipleLangs = Array.isArray(languages) && languages.length > 1;
  const completedPartsCount = hasMultipleParts
    ? videos.filter((v) => v.id && completedVideoIds.includes(v.id)).length
    : 0;

  if (!hasMultipleParts && !hasMultipleLangs) {
    return null;
  }

  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const barBg = isLightBg ? '#f1f5f9' : '#0b1120';
  const borderTop = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';

  return (
    <div
      data-testid="lesson-parts-bar"
      style={{
        display: 'flex',
        flexDirection: 'column',
        padding: '10px 14px',
        backgroundColor: barBg,
        borderTop,
        gap: '10px',
        userSelect: 'none'
      }}
    >
      {/* Linha 1: Cabeçalho alinhado (Título + Progresso à esquerda, Próxima Parte / Idioma à direita) */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
        {hasMultipleParts ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '7px', flexWrap: 'wrap' }}>
            <div style={{
              width: '22px', height: '22px', borderRadius: '6px',
              backgroundColor: 'rgba(56, 189, 248, 0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
            }}>
              <Layers size={12} color="#38bdf8" />
            </div>
            <span style={{ fontSize: '12.5px', fontWeight: 700, color: textColor }}>
              Partes da Aula
            </span>
            <span style={{ fontSize: '11px', color: subTextColor }}>
              ({videos.length} vídeos)
            </span>
            <span
              data-testid="lesson-parts-progress-badge"
              style={{
                fontSize: '10.5px',
                fontWeight: 700,
                padding: '2px 7px',
                borderRadius: '999px',
                backgroundColor: progressPct >= 100
                  ? 'rgba(34, 197, 94, 0.14)'
                  : (completedPartsCount > 0 ? 'rgba(56, 189, 248, 0.14)' : 'rgba(255, 255, 255, 0.06)'),
                color: progressPct >= 100 ? '#4ade80' : (completedPartsCount > 0 ? '#38bdf8' : subTextColor),
                border: progressPct >= 100
                  ? '1px solid rgba(34, 197, 94, 0.3)'
                  : (completedPartsCount > 0 ? '1px solid rgba(56, 189, 248, 0.3)' : '1px solid rgba(255,255,255,0.08)')
              }}
            >
              {completedPartsCount}/{videos.length} ({progressPct}%)
            </span>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Globe size={14} color="#94a3b8" />
            <span style={{ fontSize: '12.5px', fontWeight: 600, color: '#e2e8f0' }}>Idioma da Aula:</span>
          </div>
        )}

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          {hasMultipleParts && hasNextPart && onGoToNextPart && (
            <button
              type="button"
              onClick={onGoToNextPart}
              data-testid="lesson-parts-next-btn"
              style={{
                display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '4px 10px',
                borderRadius: '999px', fontSize: '11.5px', fontWeight: 700, cursor: 'pointer',
                border: '1px solid rgba(234, 179, 8, 0.45)',
                backgroundColor: 'rgba(234, 179, 8, 0.12)',
                color: '#facc15',
                transition: 'all 0.18s ease',
                whiteSpace: 'nowrap'
              }}
            >
              <span>Próxima Parte ({activeIndex + 2}/{videos.length})</span>
              <ArrowRight size={12} />
            </button>
          )}

          {/* Seletor de Idioma (quando houver múltiplos idiomas) */}
          {hasMultipleLangs && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }} data-testid="lesson-language-selector">
              {hasMultipleParts && (
                <span style={{ fontSize: '11px', color: subTextColor, display: 'flex', alignItems: 'center', gap: '4px' }}>
                  <Globe size={12} /> Idioma:
                </span>
              )}
              {languages.map((lang) => {
                const flag = LANG_FLAGS[lang.code] || '🌐';
                const isActive = lang.code === selectedLang;
                return (
                  <button
                    key={lang.code}
                    type="button"
                    onClick={() => onSelectLang && onSelectLang(lang.code)}
                    style={{
                      display: 'flex', alignItems: 'center', gap: '5px', padding: '4px 9px',
                      borderRadius: '6px', fontSize: '11.5px', fontWeight: 600, border: 'none', cursor: 'pointer',
                      backgroundColor: isActive ? '#eab308' : '#1e293b',
                      color: isActive ? '#0f172a' : '#94a3b8',
                      transition: 'all 0.15s ease'
                    }}
                    data-testid={`player-lang-btn-${lang.code}`}
                  >
                    <span>{flag}</span>
                    <span>{lang.label}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Linha 2: Faixa horizontal única e limpa com as partes uniformes */}
      {hasMultipleParts && (
        <div
          data-testid="lesson-parts-strip"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            flexWrap: 'nowrap',
            overflowX: 'auto',
            paddingBottom: '2px',
            scrollbarWidth: 'thin'
          }}
        >
          {videos.map((vid, idx) => {
            const isActive = idx === activeIndex;
            const isPartDone = Boolean(vid.id && completedVideoIds.includes(vid.id));
            const partLabel = `Parte ${idx + 1}`;
            const titleSnippet = vid.title && vid.title.toLowerCase() !== partLabel.toLowerCase() ? vid.title : null;
            const duration = vid.duration || null;

            return (
              <button
                key={vid.id || `part-${idx}`}
                type="button"
                onClick={() => onSelectPart && onSelectPart(idx, vid)}
                data-testid={`lesson-part-btn-${idx}`}
                title={titleSnippet ? `${partLabel}: ${titleSnippet}` : partLabel}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '6px 11px',
                  borderRadius: '8px',
                  fontSize: '12px',
                  fontWeight: isActive ? 700 : 500,
                  cursor: 'pointer',
                  flexShrink: 0,
                  whiteSpace: 'nowrap',
                  transition: 'all 0.18s ease',
                  border: isActive
                    ? '1px solid #38bdf8'
                    : (isPartDone ? '1px solid rgba(34, 197, 94, 0.35)' : '1px solid rgba(255, 255, 255, 0.09)'),
                  backgroundColor: isActive
                    ? 'rgba(56, 189, 248, 0.18)'
                    : (isPartDone ? 'rgba(34, 197, 94, 0.09)' : 'rgba(255, 255, 255, 0.03)'),
                  color: isActive ? '#ffffff' : (isPartDone ? '#4ade80' : textColor),
                  boxShadow: isActive ? '0 0 12px rgba(56, 189, 248, 0.25)' : 'none'
                }}
              >
                {isPartDone ? (
                  <CheckCircle2 size={13} color="#4ade80" style={{ flexShrink: 0 }} data-testid={`lesson-part-completed-${idx}`} />
                ) : (
                  <PlayCircle size={13} color={isActive ? '#38bdf8' : subTextColor} style={{ flexShrink: 0 }} />
                )}
                <span>{partLabel}</span>
                {duration && (
                  <span style={{
                    display: 'inline-flex', alignItems: 'center', gap: '3px', fontSize: '10.5px',
                    color: isActive ? '#bae6fd' : subTextColor, opacity: 0.9
                  }}>
                    <Clock size={10} />
                    {duration}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
