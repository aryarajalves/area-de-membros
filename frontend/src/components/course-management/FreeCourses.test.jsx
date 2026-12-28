import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import CourseModalInfoTab from './CourseModalInfoTab';
import CourseCard from './CourseCard';
import { CourseSelectionList } from '../user-management/CourseSelectionList';

describe('Cursos Gratuitos (Isca Digital) e Bloqueio Individual', () => {
  it('renderiza o switch de Curso Gratuito no modal e alterna o estado ao clicar', () => {
    const setIsFree = vi.fn();
    render(
      <CourseModalInfoTab
        title="Lives Semanais"
        setTitle={vi.fn()}
        description=""
        setDescription={vi.fn()}
        isFree={false}
        setIsFree={setIsFree}
        isLightBg={false}
      />
    );

    expect(screen.getByTestId('course-is-free-card')).toBeInTheDocument();
    expect(screen.getByText('Produto Pago')).toBeInTheDocument();

    const toggle = screen.getByTestId('course-is-free-toggle');
    expect(toggle).toHaveAttribute('aria-checked', 'false');
    fireEvent.click(toggle);
    expect(setIsFree).toHaveBeenCalledWith(true);
  });

  it('exibe badge Gratuito no CourseCard quando curso gratuito está liberado', () => {
    const course = {
      id: 42,
      title: 'Lives Semanais Gratuitas',
      description: 'Conteúdo aberto',
      is_free: true,
      has_access: true,
      item_type: 'course',
    };

    render(
      <CourseCard
        course={course}
        isManager={false}
        isLightBg={false}
        textColor="#f8fafc"
        subTextColor="#94a3b8"
        cardBg="#161b24"
        cardBorder="1px solid rgba(255,255,255,0.1)"
        onSelectCourse={vi.fn()}
      />
    );

    expect(screen.getByTestId('course-free-badge-42')).toHaveTextContent('Gratuito');
    expect(screen.queryByTestId('course-unpurchased-badge-42')).not.toBeInTheDocument();
  });

  it('exibe badge Acesso Bloqueado no CourseCard quando curso gratuito foi bloqueado para o aluno', () => {
    const course = {
      id: 43,
      title: 'Lives Semanais Bloqueadas',
      description: 'Bloqueado individualmente',
      is_free: true,
      has_access: false,
      item_type: 'course',
    };

    render(
      <CourseCard
        course={course}
        isManager={false}
        isLightBg={false}
        textColor="#f8fafc"
        subTextColor="#94a3b8"
        cardBg="#161b24"
        cardBorder="1px solid rgba(255,255,255,0.1)"
        onSelectCourse={vi.fn()}
      />
    );

    expect(screen.queryByTestId('course-free-badge-43')).not.toBeInTheDocument();
    expect(screen.getByTestId('course-unpurchased-badge-43')).toHaveTextContent('Acesso Bloqueado');
  });

  it('permite bloquear e desbloquear curso gratuito individualmente na CourseSelectionList', () => {
    const onToggleBlockedCourse = vi.fn();
    const courses = [
      { id: 10, title: 'Lives Semanais', is_free: true },
      { id: 11, title: 'Curso Pago VIP', is_free: false },
    ];

    const { rerender } = render(
      <CourseSelectionList
        prefix="edit"
        courses={courses}
        selectedCourseIds={[]}
        blockedCourseIds={[]}
        onToggleBlockedCourse={onToggleBlockedCourse}
        courseAccessMap={{}}
        setCourseAccessMap={vi.fn()}
        toggleCourse={vi.fn()}
        emptyText="Sem cursos"
      />
    );

    // Curso gratuito começa marcado como Gratuito (Automático)
    expect(screen.getByTestId('edit-course-free-status-10')).toHaveTextContent('Gratuito (Automático)');
    expect(screen.getByTestId('edit-course-check-10')).toBeChecked();

    // Clicar no item bloqueia o curso gratuito para este aluno
    fireEvent.click(screen.getByTestId('edit-course-item-10'));
    expect(onToggleBlockedCourse).toHaveBeenCalledWith(10, true);

    // Quando presente em blockedCourseIds, aparece desmarcado como Bloqueado p/ este aluno
    rerender(
      <CourseSelectionList
        prefix="edit"
        courses={courses}
        selectedCourseIds={[]}
        blockedCourseIds={[10]}
        onToggleBlockedCourse={onToggleBlockedCourse}
        courseAccessMap={{}}
        setCourseAccessMap={vi.fn()}
        toggleCourse={vi.fn()}
        emptyText="Sem cursos"
      />
    );

    expect(screen.getByTestId('edit-course-free-status-10')).toHaveTextContent('Bloqueado p/ este aluno');
    expect(screen.getByTestId('edit-course-check-10')).not.toBeChecked();

    // Clicar novamente desbloqueia
    fireEvent.click(screen.getByTestId('edit-course-item-10'));
    expect(onToggleBlockedCourse).toHaveBeenCalledWith(10, false);
  });
});
