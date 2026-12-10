import React from 'react';
import { Play } from 'lucide-react';

export default function ContinueWatchingStrip({
  course,
  isLightBg,
  textColor,
  subTextColor,
  onSelectCourse,
}) {
  if (!course) return null;

  const progress = typeof course.progress_percent === 'number'
    ? Math.max(0, Math.min(100, Math.round(course.progress_percent)))
    : null;

  return (
    <div
      className={`kiwify-continue-strip ${isLightBg ? 'light' : ''}`}
      data-testid="kiwify-continue-strip"
    >
      <div className="kiwify-continue-info">
        <div className="kiwify-continue-label" style={{ color: textColor }}>
          <span style={{ fontWeight: 700, color: '#10b981' }}>
            {`Continue de onde parou: ${course.title}`}
          </span>
          {progress !== null && (
            <span style={{ color: subTextColor, fontSize: '12.5px' }}>
              ({progress}% concluído)
            </span>
          )}
        </div>

        <div className="kiwify-continue-progress-track">
          <div
            className="kiwify-continue-progress-fill"
            style={{ width: `${progress !== null ? progress : 15}%` }}
          />
        </div>
      </div>

      <button
        type="button"
        className="kiwify-continue-btn"
        onClick={() => onSelectCourse(course)}
        data-testid="kiwify-continue-btn"
      >
        <Play size={15} fill="currentColor" />
        <span>Retomar aula</span>
      </button>
    </div>
  );
}
