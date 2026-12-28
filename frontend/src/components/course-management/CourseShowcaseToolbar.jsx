import React from 'react';
import { Plus, Search } from 'lucide-react';

const FILTER_OPTIONS = [
  { id: 'all', label: 'Todos' },
  { id: 'unlocked', label: 'Liberados' },
  { id: 'free', label: 'Gratuitos' },
  { id: 'locked', label: 'Bloqueados' },
  { id: 'tools', label: 'Ferramentas' },
];

export default function CourseShowcaseToolbar({
  isManager,
  isLightBg,
  textColor,
  subTextColor,
  cardBorder,
  search,
  onSearchChange,
  statusFilter,
  onStatusFilterChange,
  filteredCount,
  onOpenCreateModal,
}) {
  return (
    <>
      {/* Cabeçalho Estilo Kiwify Studio */}
      <div className="kiwify-showcase-header" data-testid="kiwify-showcase-header">
        <div className="kiwify-showcase-title-wrap">
          <div>
            <h1 className="kiwify-showcase-title" style={{ color: textColor }}>
              {isManager ? 'Cursos da Plataforma' : 'Meus Cursos'}
            </h1>
            <p className="kiwify-showcase-subtitle" style={{ color: subTextColor }}>
              Acesse os cursos, módulos e aulas disponíveis para você.
            </p>
          </div>
        </div>

        <div className="kiwify-showcase-controls course-search-card">
          <div className="kiwify-search-wrap course-search-toolbar">
            <Search size={16} color={subTextColor} className="kiwify-search-icon" />
            <input
              type="text"
              placeholder="Buscar curso por título ou descrição..."
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              className="form-control-modern course-search-input kiwify-search-input"
              style={{
                backgroundColor: isLightBg ? '#ffffff' : 'rgba(22, 27, 36, 0.9)',
                color: textColor,
                border: cardBorder,
              }}
              data-testid="search-courses-input"
            />
          </div>

          {isManager && (
            <button
              type="button"
              className="kiwify-create-btn"
              onClick={onOpenCreateModal}
              data-testid="create-course-btn"
            >
              <Plus size={18} />
              <span>Criar Curso</span>
            </button>
          )}
        </div>
      </div>

      {/* Pílulas de Filtro + Contador */}
      <div className="kiwify-filter-bar" data-testid="kiwify-filter-bar">
        <div className="kiwify-filter-pills">
          {FILTER_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onStatusFilterChange(opt.id)}
              data-testid={`course-filter-pill-${opt.id}`}
              className={`kiwify-filter-pill ${isLightBg ? 'light' : ''} ${statusFilter === opt.id ? 'active' : ''}`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <span className="course-search-count" style={{ fontSize: '13px', color: subTextColor }}>
          {filteredCount} curso(s) cadastrado(s)
        </span>
      </div>
    </>
  );
}
