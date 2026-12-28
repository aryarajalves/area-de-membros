import { useState, useEffect, useCallback } from 'react';
import { toDatetimeLocalValue } from './CourseReleaseScheduleCard';
import { preloadCourseImages } from '../../utils/imagePreloader';

export function useCourseManagement({ addToast, propBgColor = '#090d16', onThemeColorChange }) {
  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [courseToDelete, setCourseToDelete] = useState(null);
  const [editingCourse, setEditingCourse] = useState(null);
  const [salesHistoryCourse, setSalesHistoryCourse] = useState(null);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [thumbnailUrl, setThumbnailUrl] = useState('');
  const [coverImageUrl, setCoverImageUrl] = useState('');
  const [coverImagePosition, setCoverImagePosition] = useState(50);
  const [salesPageUrl, setSalesPageUrl] = useState('');
  const [orderIndex, setOrderIndex] = useState(0);
  const [agentflowKbId, setAgentflowKbId] = useState(null);
  const [agentflowKbName, setAgentflowKbName] = useState(null);
  const [itemType, setItemType] = useState('course');
  const [toolUrl, setToolUrl] = useState('');
  const [bundledCourseIds, setBundledCourseIds] = useState([]);
  const [bundleTitle, setBundleTitle] = useState('');
  const [watermarkEnabled, setWatermarkEnabled] = useState(true);
  const [isFree, setIsFree] = useState(false);
  const [releaseType, setReleaseType] = useState('immediate');
  const [releaseDate, setReleaseDate] = useState('');
  const [channelReleaseType, setChannelReleaseType] = useState('immediate');
  const [channelReleaseDate, setChannelReleaseDate] = useState('');
  const [lockedChannels, setLockedChannels] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);

  const activeBgColor = (courses[0]?.bg_color && propBgColor === '#090d16' ? courses[0].bg_color : propBgColor) || '#090d16';

  const fetchCourses = useCallback(async () => {
    setLoading(true);
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch('/api/v1/courses', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setCourses(data);
        preloadCourseImages(data);
        if (data.length > 0 && data[0].bg_color && onThemeColorChange) {
          onThemeColorChange(data[0].bg_color);
        }
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || (res.status >= 500 ? 'O servidor está iniciando. Aguarde instantes e tente novamente.' : 'Erro ao carregar cursos.'));
      }
    } catch (err) {
      addToast(err.message || 'Erro ao conectar à API.', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast, onThemeColorChange]);

  useEffect(() => {
    fetchCourses();
  }, [fetchCourses]);

  useEffect(() => {
    const handleCoursesAccessUpdated = (e) => {
      fetchCourses();
      if (e?.detail?.message) {
        addToast(e.detail.message, 'success');
      }
    };
    window.addEventListener('courses_access_updated', handleCoursesAccessUpdated);
    return () => window.removeEventListener('courses_access_updated', handleCoursesAccessUpdated);
  }, [fetchCourses, addToast]);

  const handleOpenCreateModal = () => {
    setEditingCourse(null); setTitle(''); setDescription(''); setThumbnailUrl('');
    setCoverImageUrl(''); setCoverImagePosition(50); setSalesPageUrl(''); setOrderIndex(0);
    setAgentflowKbId(null); setAgentflowKbName(null); setItemType('course'); setToolUrl('');
    setBundledCourseIds([]); setBundleTitle(''); setWatermarkEnabled(true); setIsFree(false);
    setReleaseType('immediate'); setReleaseDate(''); setChannelReleaseType('immediate');
    setChannelReleaseDate(''); setLockedChannels([]); setModalOpen(true);
  };

  const handleOpenEditModal = (course) => {
    setEditingCourse(course); setTitle(course.title); setDescription(course.description || '');
    setThumbnailUrl(course.thumbnail_url || ''); setCoverImageUrl(course.cover_image_url || '');
    setCoverImagePosition(course.cover_image_position !== undefined && course.cover_image_position !== null ? course.cover_image_position : 50);
    setSalesPageUrl(course.sales_page_url || ''); setOrderIndex(course.order_index ?? 0);
    setAgentflowKbId(course.agentflow_kb_id || null); setAgentflowKbName(course.agentflow_kb_name || null);
    setItemType(course.item_type || 'course'); setToolUrl(course.tool_url || '');
    setBundledCourseIds(course.bundled_course_ids || (course.bundled_courses ? course.bundled_courses.map((b) => b.id) : []));
    setBundleTitle(course.bundle_title || ''); setWatermarkEnabled(course.watermark_enabled !== false); setIsFree(Boolean(course.is_free));
    setReleaseType(course.release_type || 'immediate'); setReleaseDate(toDatetimeLocalValue(course.release_date));
    setChannelReleaseType(course.channel_release_type || 'immediate'); setChannelReleaseDate(toDatetimeLocalValue(course.channel_release_date));
    setLockedChannels(Array.isArray(course.locked_channels) ? course.locked_channels : []);
    setModalOpen(true);
  };

  const handleUploadImageField = async (e, setter, successMsg) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      addToast('A imagem excede o limite máximo permitido de 5 MB.', 'error');
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);
    try {
      const token = localStorage.getItem('auth_token');
      const res = await fetch('/api/v1/courses/upload-thumbnail', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      if (res.ok) {
        const data = await res.json();
        setter(data.thumbnail_url);
        addToast(successMsg, 'success');
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Erro no envio da imagem (Status ${res.status}).`);
      }
    } catch (err) {
      addToast(err.message || 'Erro ao fazer upload da imagem.', 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleUploadThumbnail = (e) =>
    handleUploadImageField(e, (url) => { setThumbnailUrl(url); if (!coverImageUrl) setCoverImageUrl(url); }, 'Thumbnail carregada com sucesso!');

  const handleUploadCoverImage = (e) =>
    handleUploadImageField(e, (url) => { setCoverImageUrl(url); if (!thumbnailUrl) setThumbnailUrl(url); }, 'Banner Hero carregado com sucesso!');

  const handleSaveCourse = async (e) => {
    e.preventDefault();
    if (!title.trim()) {
      addToast(itemType === 'tool' ? 'O nome da ferramenta é obrigatório.' : 'O título do curso é obrigatório.', 'error');
      return;
    }
    if (itemType === 'tool' && !toolUrl.trim()) {
      addToast('O link de acesso da ferramenta é obrigatório.', 'error');
      return;
    }
    if (itemType !== 'tool' && releaseType === 'specific_date' && !releaseDate) {
      addToast('Escolha a data e hora em que o curso será liberado.', 'error');
      return;
    }
    if (itemType !== 'tool' && channelReleaseType !== 'immediate' && (!lockedChannels || lockedChannels.length === 0)) {
      addToast('Selecione pelo menos 1 canal para bloquear.', 'error');
      return;
    }
    if (itemType !== 'tool' && channelReleaseType === 'specific_date' && !channelReleaseDate) {
      addToast('Escolha a data e hora em que os canais serão liberados.', 'error');
      return;
    }

    setSaving(true);
    const token = localStorage.getItem('auth_token');
    const payload = {
      title: title.trim(), description: description.trim() || null,
      thumbnail_url: thumbnailUrl.trim() || null, cover_image_url: coverImageUrl.trim() || null,
      cover_image_position: parseInt(coverImagePosition, 10) || 50,
      sales_page_url: salesPageUrl.trim() || null, order_index: parseInt(orderIndex, 10) || 0,
      agentflow_kb_id: agentflowKbId, agentflow_kb_name: agentflowKbName, bg_color: activeBgColor,
      item_type: itemType, tool_url: itemType === 'tool' ? (toolUrl.trim() || null) : null,
      bundle_title: bundleTitle.trim() || null, watermark_enabled: Boolean(watermarkEnabled), is_free: Boolean(isFree),
      release_type: itemType === 'tool' ? 'immediate' : (releaseType || 'immediate'),
      release_date: itemType !== 'tool' && releaseType === 'specific_date' && releaseDate ? new Date(releaseDate).toISOString() : null,
      channel_release_type: itemType === 'tool' ? 'immediate' : (channelReleaseType || 'immediate'),
      channel_release_date: itemType !== 'tool' && channelReleaseType === 'specific_date' && channelReleaseDate ? new Date(channelReleaseDate).toISOString() : null,
      locked_channels: itemType === 'tool' || channelReleaseType === 'immediate' ? [] : lockedChannels,
      bundled_course_ids: bundledCourseIds,
    };

    try {
      const url = editingCourse ? `/api/v1/courses/${editingCourse.id}` : '/api/v1/courses';
      const method = editingCourse ? 'PATCH' : 'POST';
      const res = await fetch(url, {
        method,
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const itemLabel = itemType === 'tool' ? 'Ferramenta' : 'Curso';
        addToast(editingCourse ? `${itemLabel} atualizado com sucesso!` : `${itemLabel} criado com sucesso!`, 'success');
        setModalOpen(false);
        fetchCourses();
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao salvar curso.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao salvar curso.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handlePromptDelete = (course) => {
    setCourseToDelete(course);
    setDeleteModalOpen(true);
  };

  const handleConfirmDelete = async () => {
    if (!courseToDelete) return;
    const token = localStorage.getItem('auth_token');
    try {
      const res = await fetch(`/api/v1/courses/${courseToDelete.id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        addToast('Curso excluído com sucesso!', 'success');
        setDeleteModalOpen(false);
        setCourseToDelete(null);
        fetchCourses();
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao excluir curso.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao excluir curso.', 'error');
    }
  };

  return {
    courses, loading, activeBgColor, fetchCourses,
    modalOpen, setModalOpen, deleteModalOpen, setDeleteModalOpen,
    courseToDelete, editingCourse, salesHistoryCourse, setSalesHistoryCourse,
    title, setTitle, description, setDescription,
    thumbnailUrl, setThumbnailUrl, coverImageUrl, setCoverImageUrl,
    coverImagePosition, setCoverImagePosition, salesPageUrl, setSalesPageUrl,
    orderIndex, setOrderIndex, agentflowKbId, setAgentflowKbId,
    agentflowKbName, setAgentflowKbName, itemType, setItemType,
    toolUrl, setToolUrl, bundledCourseIds, setBundledCourseIds,
    bundleTitle, setBundleTitle, watermarkEnabled, setWatermarkEnabled, isFree, setIsFree,
    releaseType, setReleaseType, releaseDate, setReleaseDate,
    channelReleaseType, setChannelReleaseType, channelReleaseDate, setChannelReleaseDate,
    lockedChannels, setLockedChannels, uploading, saving,
    handleOpenCreateModal, handleOpenEditModal,
    handleUploadThumbnail, handleUploadCoverImage, handleSaveCourse,
    handlePromptDelete, handleConfirmDelete,
  };
}
