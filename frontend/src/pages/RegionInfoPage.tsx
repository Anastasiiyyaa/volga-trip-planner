import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { getRegionDetail } from '../api/regions';
import { Loading } from '../components/Loading';
import { useLanguage } from '../hooks/useLanguage';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { getEmbedUrl } from '../utils/video';
import { regionDescriptions, regionTranslations, t } from '../utils/i18n';
import type { RegionDetail, RegionId } from '../types';
import styles from '../styles/app.module.css';

function isRegionId(value: string): value is RegionId {
  return ['tatarstan', 'astrakhan', 'samara', 'saratov', 'ulyanovsk', 'penza', 'volgograd', 'kalmykia'].includes(value);
}

export function RegionInfoPage() {
  const { regionId } = useParams();
  const navigate = useNavigate();
  const { language } = useLanguage();
  const sectionRef = useRef<HTMLElement | null>(null);
  const [data, setData] = useState<RegionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [galleryIndex, setGalleryIndex] = useState(0);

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
    getRegionDetail(safeRegionId, language)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch(() => {
        if (!cancelled) setData(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [safeRegionId, language]);

  useEffect(() => {
    setGalleryIndex(0);
  }, [safeRegionId, language]);

  if (!safeRegionId) {
    return (
      <section className={`${styles['section']} ${styles['content-section']}`} style={{ display: 'block' }}>
        <div className={styles['container']}><p className={styles['text-center']}>{t(language, 'load_error')}</p></div>
      </section>
    );
  }

  const regionName = regionTranslations[language][safeRegionId];
  const description = (data?.description) || regionDescriptions[language][safeRegionId] || '';
  const videoUrl = (data?.video || '').trim();
  const gallery = Array.isArray(data?.gallery) ? data.gallery : [];
  const capital = data?.capital || '';
  const population = data?.population || '';
  const geography = data?.geography || '';
  const climate = data?.climate || '';
  const history = data?.history || '';
  const flagSrc = `/images/regions/flag_${safeRegionId}.jpg`;
  const gerbSrc = `/images/regions/gerb_${safeRegionId}.jpg`;
  const mapSrc = `/images/regions/map_${safeRegionId}.jpg`;
  const embed = getEmbedUrl(videoUrl);

  const labels = {
    flag: t(language, 'flag_label'),
    coat: t(language, 'coat_label'),
    capital: t(language, 'capital_label'),
    population: t(language, 'population_label'),
    geography: t(language, 'geography_label'),
    climate: t(language, 'climate_label'),
    history: t(language, 'history_label'),
  };

  const backText = `← ${t(language, 'back_to_regions')}`;

  const moveGallery = (dir: number) => {
    if (gallery.length === 0) return;
    setGalleryIndex((prev) => (prev + dir + gallery.length) % gallery.length);
  };

  return (
    <section id="region-info" className={`${styles['section']} ${styles['content-section']}`} ref={sectionRef} style={{ display: 'block' }}>
      <div className={styles['container']}>
        <button className={styles['btn-back']} id="regionInfoBackBtn" onClick={() => navigate(`/regions/${safeRegionId}`)} type="button">
          {backText}
        </button>
        <div id="regionInfoContent">
          {loading ? <Loading /> : (
            <>
              <h2 className={styles['section-title']}>{regionName}</h2>
              <div className={`${styles['glass-card']} ${styles['region-info-desc-full']}`}>
                <p>{description}</p>
              </div>

              <div className={styles['region-details-grid2']}>
                <div className={`${styles['detail-card']} ${styles['glass-card']}`}>
                  <h3>{labels.flag}</h3>
                  <div className={styles['symbol-img-wrapper']}>
                    <img src={flagSrc} alt={labels.flag} onError={(e) => { e.currentTarget.parentElement!.innerHTML = `<span style="color:#999">${labels.flag} не загружен</span>`; }} />
                  </div>
                </div>
                <div className={`${styles['detail-card']} ${styles['glass-card']}`}>
                  <h3>{labels.coat}</h3>
                  <div className={styles['symbol-img-wrapper']}>
                    <img src={gerbSrc} alt={labels.coat} onError={(e) => { e.currentTarget.parentElement!.innerHTML = `<span style="color:#999">${labels.coat} не загружен</span>`; }} />
                  </div>
                </div>
                {capital ? <div className={`${styles['detail-card']} ${styles['glass-card']}`}><h3>{labels.capital}</h3><p>{capital}</p></div> : null}
                {population ? <div className={`${styles['detail-card']} ${styles['glass-card']}`}><h3>{labels.population}</h3><p>{population}</p></div> : null}
                {geography ? <div className={`${styles['detail-card']} ${styles['glass-card']}`}><h3>{labels.geography}</h3><p>{geography}</p></div> : null}
                {climate ? <div className={`${styles['detail-card']} ${styles['glass-card']}`}><h3>{labels.climate}</h3><p>{climate}</p></div> : null}
                {history ? <div className={`${styles['detail-card']} ${styles['full-width']} ${styles['glass-card']}`}><h3>{labels.history}</h3><p>{history}</p></div> : null}
              </div>

              <div className={styles['glass-card']}>
                <h3>🗺️ Карта региона</h3>
                <img src={mapSrc} className={styles['region-map-img']} alt="Карта региона" onError={(e) => { e.currentTarget.style.display = 'none'; }} />
              </div>

              {embed ? (
                <div className={styles['glass-card']}>
                  <h3>🎥 Видео о регионе</h3>
                  {embed.type === 'iframe' ? (
                    <iframe width="100%" height="600" src={embed.src} frameBorder="0" allowFullScreen style={{ borderRadius: '12px' }} title="Region video" />
                  ) : (
                    <video controls style={{ width: '100%', borderRadius: '12px' }}>
                      <source src={embed.src} type="video/mp4" />
                    </video>
                  )}
                </div>
              ) : null}

              {gallery.length > 0 ? (
                <div className={styles['modal-section']}>
                  <h3>🖼️ Галерея</h3>
                  <div className={styles['region-gallery']} id="regionGallery">
                    <button className={`${styles['gallery-btn']} ${styles['gallery-btn-prev']}`} onClick={() => moveGallery(-1)} type="button">&#8249;</button>
                    <div className={styles['gallery-track']} id="galleryTrack" style={{ transform: `translateX(-${galleryIndex * 100}%)` }}>
                      {gallery.map((f, i) => (
                        <img key={`${f}-${i}`} className={styles['gallery-slide']} src={`/images/regions/galerey/${f}`} alt={`Фото ${i + 1}`} onError={(e) => { e.currentTarget.style.display = 'none'; }} />
                      ))}
                    </div>
                    <button className={`${styles['gallery-btn']} ${styles['gallery-btn-next']}`} onClick={() => moveGallery(1)} type="button">&#8250;</button>
                  </div>
                  <div className={styles['gallery-dots']} id="galleryDots">
                    {gallery.map((_, i) => (
                      <span
                        key={i}
                        className={`${styles['gallery-dot']} ${i === galleryIndex ? styles['active'] : ''}`}
                        onClick={() => setGalleryIndex(i)}
                      />
                    ))}
                  </div>
                </div>
              ) : null}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
