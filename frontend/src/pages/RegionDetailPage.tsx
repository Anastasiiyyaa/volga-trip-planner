import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { getAttractions } from '../api/attractions';
import { AttractionCard } from '../components/AttractionCard';
import { Loading } from '../components/Loading';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { CATEGORIES, PRICE_OPTIONS } from '../utils/constants';
import { regionDescriptions, regionTranslations, t } from '../utils/i18n';
import type { Attraction, RegionId } from '../types';
import styles from '../styles/app.module.css';

function isRegionId(value: string): value is RegionId {
  return ['tatarstan', 'astrakhan', 'samara', 'saratov', 'ulyanovsk', 'penza', 'volgograd', 'kalmykia'].includes(value);
}

export function RegionDetailPage() {
  const { regionId } = useParams();
  const navigate = useNavigate();
  const { language } = useLanguage();
  const { openAttraction } = useModal();
  const sectionRef = useRef<HTMLElement | null>(null);
  const [category, setCategory] = useState('');
  const [price, setPrice] = useState('');
  const [items, setItems] = useState<Attraction[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const safeRegionId: RegionId | null = useMemo(() => {
    if (regionId && isRegionId(regionId)) return regionId;
    return null;
  }, [regionId]);

  useSectionBackground(sectionRef, safeRegionId ? `/images/fon_${safeRegionId}.jpg` : null);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [safeRegionId]);

  useEffect(() => {
    if (!safeRegionId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    getAttractions({ region: safeRegionId, category: category || undefined, price: price || undefined, lang: language })
      .then((data) => {
        if (!cancelled) setItems(data);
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
  }, [safeRegionId, category, price, language]);

  if (!safeRegionId) {
    return (
      <section className={`${styles['section']} ${styles['content-section']}`} style={{ display: 'block' }}>
        <div className={styles['container']}>
          <p className={styles['text-center']}>{t(language, 'load_error')}</p>
        </div>
      </section>
    );
  }

  const name = regionTranslations[language][safeRegionId];
  const desc = regionDescriptions[language][safeRegionId];

  return (
    <section id="region-detail" className={`${styles['section']} ${styles['content-section']}`} ref={sectionRef} style={{ display: 'block' }}>
      <div className={styles['container']}>
        <div className={styles['region-detail-header']}>
          <button className={styles['btn-back']} onClick={() => navigate('/regions')} type="button">
            {t(language, 'back_to_regions')}
          </button>
          <h2 className={styles['section-title']} id="regionTitle">{name}</h2>
          <button
            id="regionInfoBtn"
            className={styles['btn-region-info']}
            style={{ visibility: 'visible' }}
            onClick={() => navigate(`/regions/${safeRegionId}/info`)}
            type="button"
          >
            {t(language, 'region_info_button')}
          </button>
        </div>
        <p className={styles['region-detail-description']} id="regionDescription">{desc}</p>

        <div className={styles['filters']}>
          <div className={styles['filter-group']}>
            <label>{t(language, 'category')}</label>
            <select id="categoryFilter" className={styles['filter-select']} value={category} onChange={(e) => setCategory(e.target.value)}>
              {CATEGORIES.map((opt) => (
                <option key={opt.value || 'all'} value={opt.value}>
                  {opt.value === '' ? t(language, 'all') : t(language, opt.key)}
                </option>
              ))}
            </select>
          </div>

          <div className={styles['filter-group']}>
            <label>{t(language, 'price')}</label>
            <select id="priceFilter" className={styles['filter-select']} value={price} onChange={(e) => setPrice(e.target.value)}>
              {PRICE_OPTIONS.map((opt) => (
                <option key={opt.value || 'any'} value={opt.value}>
                  {t(language, opt.key)}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className={styles['attractions-grid']} id="attractionsGrid">
          {loading ? <Loading /> : null}
          {!loading && error ? <p className={styles['text-center']}>{error}</p> : null}
          {!loading && !error && items.length === 0 ? <p className={styles['text-center']}>{t(language, 'no_attractions')}</p> : null}
          {!loading && !error ? items.map((a) => <AttractionCard key={a.id} attraction={a} onOpen={openAttraction} />) : null}
        </div>
      </div>
    </section>
  );
}
