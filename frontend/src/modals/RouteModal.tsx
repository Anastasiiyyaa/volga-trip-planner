import { useEffect, useState } from 'react';
import { getAttraction } from '../api/attractions';
import { getRoute } from '../api/routes';
import { createAudio } from '../api/audio';
import { CommentsSection } from '../components/CommentsSection';
import { Loading } from '../components/Loading';
import { useFavorites } from '../hooks/useFavorites';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useToast } from '../hooks/useToast';
import { t } from '../utils/i18n';
import type { Attraction, GeneratedRoute, RouteItem } from '../types';
import styles from '../styles/app.module.css';

// local helper because i18n exports durationLabels? no - it's in constants
import { durationLabels as durationLabelsMap } from '../utils/constants';

export function RouteModal() {
  const { modal, closeModal, openAttraction } = useModal();
  const { language } = useLanguage();
  const { isFavoriteRoute, toggleFavoriteRoute } = useFavorites();
  const { showToast } = useToast();
  const [route, setRoute] = useState<RouteItem | null>(null);
  const [generated, setGenerated] = useState<GeneratedRoute | null>(null);
  const [attractions, setAttractions] = useState<Attraction[]>([]);
  const [loading, setLoading] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [audioLoading, setAudioLoading] = useState(false);

  const isRoute = modal.type === 'route';
  const isGenerated = modal.type === 'generatedRoute';
  const open = isRoute || isGenerated;
  const routeId = isRoute ? modal.id : null;

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setAudioUrl(null);
    setAttractions([]);
    setRoute(null);
    setGenerated(null);

    const run = async () => {
      setLoading(true);
      try {
        if (isGenerated) {
          if (!cancelled) setGenerated(modal.route);
          return;
        }
        if (!routeId) return;
        const data = await getRoute(routeId, language);
        if (cancelled) return;
        setRoute(data);
        if (data.attraction_ids) {
          const ids = data.attraction_ids.split(',').map((s) => s.trim()).filter(Boolean);
          const loaded: Attraction[] = [];
          for (const aid of ids) {
            try {
              const a = await getAttraction(aid, language);
              loaded.push(a);
            } catch {
              // skip
            }
          }
          if (!cancelled) setAttractions(loaded);
        }
      } catch {
        if (!cancelled) {
          setRoute(null);
          setGenerated(null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    void run();
    return () => { cancelled = true; };
  }, [open, isGenerated, routeId, language, modal]);

  if (!open) return null;

  const onPlayAudio = async (text: string) => {
    setAudioLoading(true);
    showToast('Генерируем аудио...');
    try {
      const data = await createAudio(text, language);
      if (data.audio_url) {
        setAudioUrl(data.audio_url);
        showToast('Аудио готово!');
        setTimeout(() => {
          const el = document.getElementById('routeAudioPlayer') as HTMLAudioElement | null;
          if (el) void el.play().catch(() => undefined);
        }, 0);
      }
    } catch {
      showToast('Ошибка генерации аудио');
    } finally {
      setAudioLoading(false);
    }
  };

  const durMap = durationLabelsMap[language] || durationLabelsMap.ru;

  return (
    <div id="routeModal" className={`${styles['modal']} ${styles['active']}`} onClick={(e) => { if (e.target === e.currentTarget) closeModal(); }}>
      <div className={`${styles['modal-content']} ${styles['modal-large']}`}>
        <span className={styles['modal-close']} onClick={closeModal}>&times;</span>
        <div className={styles['modal-body']} id="routeModalBody">
          {loading ? <Loading /> : null}
          {!loading && isGenerated && generated ? (
            <>
              <h2>{generated.name}</h2>
              <div className={styles['modal-section']}><p>{generated.description}</p></div>
              <div className={styles['modal-section']}>
                <div className={styles['card-meta']}>
                  <span className={styles['card-tag']}>⏱️ {durMap[generated.duration] || generated.duration}</span>
                  <span className={styles['card-tag']}>🎯 {t(language, generated.type) || generated.type}</span>
                </div>
              </div>
              <div className={styles['modal-section']}>
                <h3>{t(language, 'points')} ({generated.points.length})</h3>
                {generated.points.map((point, index) => (
                  <div
                    key={point.id || index}
                    style={{ marginBottom: '1.5rem', padding: '1rem', background: 'var(--bg-light)', borderRadius: '8px', cursor: 'pointer', transition: 'box-shadow 0.2s' }}
                    onClick={() => { closeModal(); openAttraction(point.id); }}
                    onMouseOver={(e) => { e.currentTarget.style.boxShadow = 'var(--shadow-hover)'; }}
                    onMouseOut={(e) => { e.currentTarget.style.boxShadow = ''; }}
                  >
                    <h4 style={{ color: 'var(--primary-color)', marginBottom: '0.5rem' }}>{index + 1}. {point.name}</h4>
                    <p style={{ color: '#666' }}>{point.description || ''}</p>
                  </div>
                ))}
              </div>
            </>
          ) : null}
          {!loading && isRoute && route ? (
            <>
              {route.photo ? <img src={`/images/routes/${route.photo}`} className={styles['modal-image']} alt={route.name} onError={(e) => { e.currentTarget.style.display = 'none'; }} /> : null}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: '1rem' }}>
                <h2>{route.name}</h2>
                <button
                  className={`${styles['favorite-btn']} ${isFavoriteRoute(route.id) ? styles['active'] : ''}`}
                  onClick={() => {
                    const added = toggleFavoriteRoute(route.id);
                    showToast(added ? 'Маршрут добавлен в избранное' : 'Маршрут удален из избранного');
                  }}
                  type="button"
                >
                  {isFavoriteRoute(route.id) ? '⭐' : '☆'}
                </button>
              </div>
              <div className={styles['modal-section']}>
                <p>{route.description || ''}</p>
              </div>
              <div className={styles['modal-section']}>
                <div className={styles['card-meta']}>
                  {route.duration_text ? <span className={styles['card-tag']}>⏱️ {t(language, 'duration')}: {route.duration_text}</span> : null}
                  {route.distance ? <span className={styles['card-tag']}>🚶 {t(language, 'distance')}: {route.distance}</span> : null}
                  {route.difficulty ? <span className={styles['card-tag']}>⭐ {t(language, 'difficulty')}: {route.difficulty}</span> : null}
                  {route.transport ? <span className={styles['card-tag']}>🚗 {t(language, 'transport')}: {route.transport}</span> : null}
                </div>
              </div>
              {route.points ? <div className={styles['modal-section']}><h3>{t(language, 'points')}</h3><p style={{ whiteSpace: 'pre-line' }}>{route.points}</p></div> : null}
              {attractions.length > 0 ? (
                <div className={styles['modal-section']}>
                  <h3>{t(language, 'route_attractions')}</h3>
                  {attractions.map((attr) => (
                    <div
                      key={attr.id}
                      style={{ marginBottom: '1rem', padding: '0.85rem', border: '1px solid #eee', borderRadius: '8px', cursor: 'pointer', transition: 'background 0.2s' }}
                      onClick={() => { closeModal(); openAttraction(attr.id); }}
                      onMouseOver={(e) => { e.currentTarget.style.background = '#fff8dc'; }}
                      onMouseOut={(e) => { e.currentTarget.style.background = ''; }}
                    >
                      <strong style={{ color: 'var(--primary-color)' }}>{attr.name}</strong>
                      {attr.description ? <p style={{ color: '#666', fontSize: '0.9rem', marginTop: '0.3rem' }}>{attr.description.substring(0, 130)}...</p> : null}
                    </div>
                  ))}
                </div>
              ) : null}
              {(route.audio_guide || route.description) ? (
                <div className={styles['modal-section']}>
                  <h3>{t(language, 'audio_guide')}</h3>
                  <button className={`${styles['btn']} ${styles['btn-primary']}`} onClick={() => void onPlayAudio((route.audio_guide || route.description || '').trim())} disabled={audioLoading} type="button">{t(language, 'play_audio')}</button>
                  <audio id="routeAudioPlayer" className={styles['audio-player']} controls style={{ display: audioUrl ? 'block' : 'none', marginTop: '1rem', width: '100%' }} src={audioUrl ?? undefined} />
                </div>
              ) : null}
            </>
          ) : null}
          {!loading && isRoute && !route ? <p>{t(language, 'load_error')}</p> : null}
        </div>
        {isRoute && routeId ? <CommentsSection type="route" targetId={routeId} listId="commentsListRoute" /> : null}
      </div>
    </div>
  );
}
