import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import CourseShowcaseToolbar from './CourseShowcaseToolbar';

describe('CourseShowcaseToolbar Component', () => {
  const defaultProps = {
    isManager: false,
    isLightBg: false,
    textColor: '#f8fafc',
    subTextColor: '#94a3b8',
    cardBorder: '1px solid rgba(255, 255, 255, 0.1)',
    search: '',
    onSearchChange: vi.fn(),
    statusFilter: 'all',
    onStatusFilterChange: vi.fn(),
    filteredCount: 4,
    onOpenCreateModal: vi.fn(),
  };

  it('renders "Meus Cursos" for students and hides create button', () => {
    render(<CourseShowcaseToolbar {...defaultProps} />);
    expect(screen.getByText('Meus Cursos')).toBeInTheDocument();
    expect(screen.queryByTestId('create-course-btn')).not.toBeInTheDocument();
  });

  it('renders "Cursos da Plataforma" and create button for managers', () => {
    const onOpenCreateModal = vi.fn();
    render(<CourseShowcaseToolbar {...defaultProps} isManager={true} onOpenCreateModal={onOpenCreateModal} />);
    expect(screen.getByText('Cursos da Plataforma')).toBeInTheDocument();
    const createBtn = screen.getByTestId('create-course-btn');
    fireEvent.click(createBtn);
    expect(onOpenCreateModal).toHaveBeenCalledTimes(1);
  });

  it('triggers filter pill and search callbacks', () => {
    const onSearchChange = vi.fn();
    const onStatusFilterChange = vi.fn();
    render(
      <CourseShowcaseToolbar
        {...defaultProps}
        onSearchChange={onSearchChange}
        onStatusFilterChange={onStatusFilterChange}
      />
    );

    fireEvent.change(screen.getByTestId('search-courses-input'), { target: { value: 'React' } });
    expect(onSearchChange).toHaveBeenCalledWith('React');

    fireEvent.click(screen.getByTestId('course-filter-pill-unlocked'));
    expect(onStatusFilterChange).toHaveBeenCalledWith('unlocked');

    fireEvent.click(screen.getByTestId('course-filter-pill-free'));
    expect(onStatusFilterChange).toHaveBeenCalledWith('free');
  });
});
