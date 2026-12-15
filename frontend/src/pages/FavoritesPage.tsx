import { useEffect, useRef, useState } from 'react';
import { getAttraction } from '../api/attractions';
import { getRoute } from '../api/routes';
import { AttractionCard } from '../components/AttractionCard';
import { Loading } from '../components/Loading';
import { RouteCard } from '../components/RouteCard';
import { useFavorites } from '../hooks/useFavorites';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { t } from '../utils/i18n';
import type { Attraction, RouteItem } from '../types';
import styles from '../styles/app.module.css';

export function FavoritesPage() {
  const { language } = useLanguage();
  const { favorites, favoriteRoutes } = useFavorites();
  const { openAttraction, openRoute } = useModal();
  const sectionRef = useRef<HTMLElement | null>(null);
  const [tab, setTab] = useState<'attractions' | 'routes'>('attractions');
  const [favAttractions, setFavAttractions] = useState<Attraction[]>([]);
  const [favRoutes, setFavRoutes] = useState<RouteItem[]>([]);
  const [loadingA, setLoadingA] = useState(false);
  const [loadingR, setLoadingR] = useState(false);
  useSectionBackground(sectionRef, '/images/izb.jpg');

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoadingA(true);
      try {
        const results = await Promise.all(
          favorites.map(async (id) => {
            try {
              return await getAttraction(id, language);
            } catch {
              return null;
            }
          }),
        );
        if (!cancelled) setFavAttractions(results.filter((x): x is Attraction => x !== null));
      } finally {
        if (!cancelled) setLoadingA(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [favorites, language]);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoadingR(true);
      try {
        const results = await Promise.all(
          favoriteRoutes.map(async (id) => {
            try {
              return await getRoute(id, language);
            } catch {
              return null;
            }
          }),
        );
        if (!cancelled) setFavRoutes(results.filter((x): x is RouteItem => x !== null));
      } finally {
        if (!cancelled) setLoadingR(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [favoriteRoutes, language]);

  return (
    <section id="favorites" className={`${styles['section']} ${styles['content-section']}`} ref={sectionRef} style={{ display: 'block' }}>
      <div className={styles['container']}>
        <h2 className={styles['section-title']}>{t(language, 'my_favorites')}</h2>

        <div className={styles['favorites-tabs']}>
          <button
            className={`${styles['tab-btn']} ${tab === 'attractions' ? styles['active'] : ''}`}
            data-tab="fav-attractions"
            onClick={() => setTab('attractions')}
            type="button"
          >
            {t(language, 'fav_attractions')}
          </button>
          <button
            className={`${styles['tab-btn']} ${tab === 'routes' ? styles['active'] : ''}`}
            data-tab="fav-routes"
            onClick={() => setTab('routes')}
            type="button"
          >
            {t(language, 'fav_routes')}
          </button>
        </div>

        <div id="fav-attractions" className={`${styles['tab-content']} ${tab === 'attractions' ? styles['active'] : ''}`}>
          <div className={styles['attractions-grid']} id="favAttractionsGrid">
            {loadingA ? <Loading /> : null}
            {!loadingA && favorites.length === 0 ? <div className={styles['empty-favorites']}>{t(language, 'no_fav_attractions')}</div> : null}
            {!loadingA ? favAttractions.map((a) => <AttractionCard key={a.id} attraction={a} onOpen={openAttraction} />) : null}
          </div>
        </div>

        <div id="fav-routes" className={`${styles['tab-content']} ${tab === 'routes' ? styles['active'] : ''}`}>
          <div className={styles['routes-grid']} id="favRoutesGrid">
            {loadingR ? <Loading /> : null}
            {!loadingR && favoriteRoutes.length === 0 ? <div className={styles['empty-favorites']}>{t(language, 'no_fav_routes')}</div> : null}
            {!loadingR ? favRoutes.map((r) => <RouteCard key={r.id} route={r} onOpen={openRoute} />) : null}
          </div>
        </div>
      </div>
    </section>
  );
}
