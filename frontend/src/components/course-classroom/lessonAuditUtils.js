// Utilidades de auditoria pedagógica e técnica de aulas (Super Admin)
export function isClientBadLessonTitle(title, importIdentifier = '', hasDescription = false) {
  const t = (title || '').trim();
  if (t.length < 8) return true;

  // UUID ou hash longo (ex: 2a8bcc96-3336-462f-a0a0-cacde04f86b9)
  if (/^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/.test(t)) {
    return true;
  }
  if (/^[0-9a-fA-F_-]{16,}$/.test(t)) {
    return true;
  }

  // Extensão de arquivo ou prefixo bruto de gravação
  if (/\.(mp4|mov|mkv|webm|avi)$/i.test(t)) return true;
  if (/(^vid_|^img_|^mvi_|whatsapp video|screen recording|_1080p|_720p)/i.test(t)) return true;
  if (t.includes('_') && !t.includes(' ')) return true;

  // Genérico demais ("Aula 1", "Vídeo 02", "Sem título")
  if (/^(aula|video|vídeo|lesson|parte|modulo|módulo|sem t[íi]tulo)\s*[-#:]?\s*\d*$/i.test(t)) {
    return true;
  }

  if (importIdentifier && !hasDescription) {
    const rawBase = importIdentifier.replace(/\.[^/.]+$/, '').trim().toLowerCase();
    const rawClean = rawBase.replace(/^[\d\s._-]+/, '').trim();
    const tClean = t.toLowerCase().replace(/^[\d\s._-]+/, '').trim();
    if (rawClean && tClean === rawClean && !t.includes(':') && t.length < 28) {
      return true;
    }
  }

  return false;
}

export function buildClientLessonAudit(lesson, serverEntry = null) {
  const isVideo = (lesson?.content_type || 'video') === 'video';
  const vUrl = lesson?.video_url || lesson?.videos?.[0]?.video_url || '';
  const cleanUrl = vUrl.split('?')[0].toLowerCase();
  const isRawExt = /\.(mov|mkv|avi|webm)$/i.test(cleanUrl);

  const descText = (lesson?.description || '').trim();
  const missingDescription = serverEntry?.missing_description ?? descText.length < 25;
  const missingThumbnail = serverEntry?.missing_thumbnail ?? !Boolean((lesson?.thumbnail_url || '').trim());

  const unoptimizedVideo =
    serverEntry?.unoptimized_video ??
    (isVideo && Boolean(vUrl) && (isRawExt || lesson?.is_optimized === false));

  const hasLocalChapters =
    Array.isArray(lesson?.chapters) && lesson.chapters.length > 0
      ? true
      : Boolean(lesson?.transcription?.chapters && lesson.transcription.chapters !== '[]');

  const missingChapters =
    serverEntry?.missing_chapters ??
    (isVideo ? !hasLocalChapters && lesson?.has_chapters !== true : false);

  const badTitle =
    serverEntry?.bad_title ??
    isClientBadLessonTitle(lesson?.title, lesson?.import_identifier, !missingDescription);

  const missingRag = serverEntry?.missing_rag ?? false;
  const ragChunksCount = serverEntry?.rag_chunks_count ?? 0;

  let localMissingMindmap = false;
  if (isVideo) {
    const atts = Array.isArray(lesson?.attachments) ? lesson.attachments : [];
    const mindmaps = atts.filter((a) => {
      const ftype = (a?.file_type || '').toLowerCase();
      const furl = (a?.file_url || '').toLowerCase().split('?')[0];
      const title = (a?.title || '').toLowerCase();
      return ftype === 'html' || furl.endsWith('.html') || title.includes('mapa mental');
    });
    const vids = Array.isArray(lesson?.videos) ? lesson.videos : [];
    if (vids.length <= 1) {
      localMissingMindmap = mindmaps.length === 0;
    } else {
      const firstId = vids[0]?.id;
      const coveredIds = new Set(mindmaps.map((a) => a.video_id).filter((id) => id != null));
      const hasLegacyNull = mindmaps.some((a) => a.video_id == null);
      const covered = vids.filter((v) => coveredIds.has(v.id) || (hasLegacyNull && v.id === firstId)).length;
      localMissingMindmap = covered < vids.length;
    }
  }
  const missingMindmap = serverEntry?.missing_mindmap ?? localMissingMindmap;

  let localMissingExactTimestamps = false;
  if (isVideo) {
    const vids = Array.isArray(lesson?.videos) ? lesson.videos : [];
    if (vids.length === 0) {
      localMissingExactTimestamps = true;
    } else {
      const coveredTs = vids.filter((v) => {
        if (!v?.summary_data_json) return false;
        try {
          const parsed = typeof v.summary_data_json === 'string' ? JSON.parse(v.summary_data_json) : v.summary_data_json;
          return Array.isArray(parsed?.segments) && parsed.segments.length > 0;
        } catch {
          return false;
        }
      }).length;
      localMissingExactTimestamps = coveredTs < vids.length;
    }
  }
  const missingExactTimestamps = serverEntry?.missing_exact_timestamps ?? localMissingExactTimestamps;

  const anyIssue = Boolean(
    unoptimizedVideo ||
      missingDescription ||
      missingChapters ||
      missingThumbnail ||
      badTitle
  );

  return {
    lesson_id: lesson?.id,
    unoptimized_video: Boolean(unoptimizedVideo),
    missing_description: Boolean(missingDescription),
    missing_chapters: Boolean(missingChapters),
    missing_thumbnail: Boolean(missingThumbnail),
    bad_title: Boolean(badTitle),
    missing_rag: Boolean(missingRag),
    missing_mindmap: Boolean(missingMindmap),
    missing_exact_timestamps: Boolean(missingExactTimestamps),
    rag_chunks_count: ragChunksCount,
    any_issue: anyIssue,
    size_mb: serverEntry?.size_mb || 0,
    format: serverEntry?.format || (isRawExt ? cleanUrl.split('.').pop().toUpperCase() : '')
  };
}
