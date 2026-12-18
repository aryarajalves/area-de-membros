import React from 'react';
import { Clock } from 'lucide-react';

function renderTimestamps(text, onTimestampClick, keyPrefix) {
  const timeRegex = /\b(\d{1,2}:\d{2}(?::\d{2})?)\b/g;
  const elements = [];
  let lastIndex = 0;
  let match;

  while ((match = timeRegex.exec(text)) !== null) {
    const matchIndex = match.index;
    const timeStr = match[1];

    if (matchIndex > lastIndex) {
      elements.push(text.substring(lastIndex, matchIndex));
    }

    elements.push(
      <button
        key={`${keyPrefix}-ts-${matchIndex}`}
        type="button"
        onClick={() => onTimestampClick(timeStr)}
        title={`Pular vídeo para ${timeStr}`}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '3px',
          backgroundColor: 'rgba(168, 85, 247, 0.2)',
          color: '#c084fc',
          border: '1px solid rgba(168, 85, 247, 0.45)',
          borderRadius: '6px',
          padding: '1px 6px',
          fontSize: '12px',
          fontWeight: 700,
          cursor: 'pointer',
          margin: '0 2px',
          verticalAlign: 'baseline',
          transition: 'all 0.15s ease',
        }}
        data-testid={`btn-seek-timestamp-${timeStr}`}
      >
        <Clock size={11} />
        <span>{timeStr}</span>
      </button>
    );

    lastIndex = timeRegex.lastIndex;
  }

  if (lastIndex < text.length) {
    elements.push(text.substring(lastIndex));
  }

  return elements;
}

function renderInlineFormatting(line, onTimestampClick, lineIdx) {
  // Suporta links Markdown [texto](https://...) e negrito **texto** ou *texto* (estilo WhatsApp)
  const tokenRegex = /(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|\*\*([^*]+?)\*\*|\*([^*\s][^*]*?[^*\s]|[^*\s])\*)/g;
  const nodes = [];
  let lastIndex = 0;
  let match;
  let tokenIdx = 0;

  while ((match = tokenRegex.exec(line)) !== null) {
    if (match.index > lastIndex) {
      const plain = line.substring(lastIndex, match.index);
      nodes.push(...renderTimestamps(plain, onTimestampClick, `l${lineIdx}-p${tokenIdx}`));
    }

    if (match[2] && match[3]) {
      const linkText = match[2];
      const href = match[3];
      nodes.push(
        <a
          key={`l${lineIdx}-a${tokenIdx}`}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            color: '#c084fc',
            textDecoration: 'underline',
            fontWeight: 600,
          }}
        >
          {linkText}
        </a>
      );
    } else {
      const boldText = match[4] ?? match[5] ?? '';
      nodes.push(
        <strong key={`l${lineIdx}-b${tokenIdx}`} style={{ fontWeight: 700 }}>
          {renderTimestamps(boldText, onTimestampClick, `l${lineIdx}-b${tokenIdx}`)}
        </strong>
      );
    }

    tokenIdx += 1;
    lastIndex = tokenRegex.lastIndex;
  }

  if (lastIndex < line.length) {
    nodes.push(...renderTimestamps(line.substring(lastIndex), onTimestampClick, `l${lineIdx}-end`));
  }

  return nodes;
}

export function renderFormattedTutorText(content, onTimestampClick) {
  if (!content) return null;
  const lines = String(content).split('\n');
  return lines.map((line, idx) => {
    const headingMatch = line.match(/^\s{0,3}#{1,3}\s+(.+)$/);
    const lineNode = headingMatch ? (
      <strong key={`heading-${idx}`} style={{ fontWeight: 700 }}>
        {renderInlineFormatting(headingMatch[1], onTimestampClick, idx)}
      </strong>
    ) : (
      <React.Fragment key={`line-${idx}`}>
        {renderInlineFormatting(line, onTimestampClick, idx)}
      </React.Fragment>
    );

    if (idx < lines.length - 1) {
      return (
        <React.Fragment key={`wrap-${idx}`}>
          {lineNode}
          {'\n'}
        </React.Fragment>
      );
    }
    return lineNode;
  });
}
