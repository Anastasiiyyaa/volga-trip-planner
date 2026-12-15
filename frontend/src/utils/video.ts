export function extractYouTubeId(url: string): string | null {
  const regExp = /^.*(youtu.be\/|v\/|u\/\w\/|embed\/|watch\?v=|&v=)([^#&?]*).*/;
  const match = url.match(regExp);
  return match && match[2].length === 11 ? match[2] : null;
}

export function extractVKId(url: string): string | null {
  let match = url.match(/video(-?\d+_\d+)/);
  if (match) return match[1];
  match = url.match(/z=video(-?\d+_\d+)/);
  return match ? match[1] : null;
}

export function extractRutubeId(url: string): string | null {
  const match = url.match(/rutube\.ru\/video\/([a-zA-Z0-9]+)/);
  return match ? match[1] : null;
}

export function getEmbedUrl(url: string): { type: 'iframe'; src: string } | { type: 'video'; src: string } | null {
  const trimmed = url.trim();
  if (!trimmed) return null;
  if (trimmed.includes('youtube.com') || trimmed.includes('youtu.be')) {
    const vid = extractYouTubeId(trimmed);
    if (vid) return { type: 'iframe', src: `https://www.youtube.com/embed/${vid}` };
  } else if (trimmed.includes('vk.com/video')) {
    const vkId = extractVKId(trimmed);
    if (vkId) {
      const [owner, id] = vkId.split('_');
      return { type: 'iframe', src: `https://vk.com/video_ext.php?oid=${owner}&id=${id}&hd=2` };
    }
  } else if (trimmed.includes('rutube.ru')) {
    const rutubeId = extractRutubeId(trimmed);
    if (rutubeId) return { type: 'iframe', src: `https://rutube.ru/play/embed/${rutubeId}` };
  } else {
    return { type: 'video', src: trimmed };
  }
  return null;
}
