import { useEffect, useRef, useState } from 'react';
import { getRoutes } from '../api/routes';
import { Loading } from '../components/Loading';
import { RouteCard } from '../components/RouteCard';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { t } from '../utils/i18n';
import type { RouteItem } from '../types';
import styles from '../styles/app.module.css';

const ROUTE_TYPE_BUTTONS = [
  { type: '', key: 'all' },
  { type: 'archaeology', key: 'archaeology' },
  { type: 'religion', key: 'religion' },
  { type: 'ethno', key: 'ethno' },
  { type: 'family', key: 'family' },
  { type: 'walking', key: 'walking' },
  { type: 'cycling', key: 'cycling' },
];

export function RoutesPage() {
  const { language } = useLanguage();
  const { openRoute, openGenerateRoute } = useModal();
  const sectionRef = useRef<HTMLElement | null>(null);
  const [activeType, setActiveType] = useState('');
  const [routes, setRoutes] = useState<RouteItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useSectionBackground(sectionRef, '/images/marsh.jpg');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getRoutes({ type: activeType || undefined, lang: language })
      .then((data) => {
        if (!cancelled) setRoutes(data);
      })
      .catch(() => {
        if (!cancelled) setError(t(language, 'load_error'));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeType, language]);

  return (
    <section id="routes" className={`${styles['section']} ${styles['content-section']}`} ref={sectionRef} style={{ display: 'block' }}>
      <div className={styles['container']}>
        <h2 className={styles['section-title']}>{t(language, 'ready_routes')}</h2>

        <div className={styles['route-types']}>
          {ROUTE_TYPE_BUTTONS.map((btn) => (
            <button
              key={btn.type || 'all'}
              className={`${styles['route-type-btn']} ${activeType === btn.type ? styles['active'] : ''}`}
              data-type={btn.type}
              onClick={() => setActiveType(btn.type)}
              type="button"
            >
              {btn.type === '' ? t(language, 'all') : t(language, btn.key)}
            </button>
          ))}
        </div>

        <button className={`${styles['btn']} ${styles['btn-primary']} ${styles['generate-route-btn']}`} onClick={openGenerateRoute} data-i18n="generate_route" type="button">
          {t(language, 'generate_route')}
        </button>

        <div className={styles['routes-grid']} id="routesGrid">
          {loading ? <Loading /> : null}
          {!loading && error ? <p className={styles['text-center']}>{error}</p> : null}
          {!loading && !error && routes.length === 0 ? <p className={styles['text-center']}>{t(language, 'no_attractions')}</p> : null}
          {!loading && !error ? routes.map((route) => <RouteCard key={route.id} route={route} onOpen={openRoute} />) : null}
        </div>
      </div>
    </section>
  );
}
