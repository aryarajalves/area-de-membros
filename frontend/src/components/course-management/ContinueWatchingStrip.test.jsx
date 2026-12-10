import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import ContinueWatchingStrip from './ContinueWatchingStrip';

describe('ContinueWatchingStrip Component', () => {
  it('returns null when no course is provided', () => {
    const { container } = render(
      <ContinueWatchingStrip
        course={null}
        isLightBg={false}
        textColor="#f8fafc"
        subTextColor="#94a3b8"
        onSelectCourse={vi.fn()}
      />
    );
    expect(container.firstChild).toBeNull();
  });

  it('renders course title, progress and calls onSelectCourse on button click', () => {
    const onSelectCourse = vi.fn();
    const course = { id: 10, title: 'Formação Fullstack Pro', progress_percent: 64 };
    render(
      <ContinueWatchingStrip
        course={course}
        isLightBg={false}
        textColor="#f8fafc"
        subTextColor="#94a3b8"
        onSelectCourse={onSelectCourse}
      />
    );

    expect(screen.getByTestId('kiwify-continue-strip')).toBeInTheDocument();
    expect(screen.getByText(/Formação Fullstack Pro/)).toBeInTheDocument();
    expect(screen.getByText('(64% concluído)')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('kiwify-continue-btn'));
    expect(onSelectCourse).toHaveBeenCalledWith(course);
  });
});
