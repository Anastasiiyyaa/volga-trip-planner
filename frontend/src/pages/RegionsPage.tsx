import { useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLanguage } from '../hooks/useLanguage';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { REGIONS } from '../utils/constants';
import { regionDescriptions, regionTranslations, t } from '../utils/i18n';
import type { RegionId } from '../types';
import styles from '../styles/app.module.css';

export function RegionsPage() {
  const { language } = useLanguage();
  const navigate = useNavigate();
  const sectionRef = useRef<HTMLElement | null>(null);
  useSectionBackground(sectionRef, '/images/reg.jpg');

  return (
    <section id="regions" className={`${styles['section']} ${styles['content-section']}`} ref={sectionRef} style={{ display: 'block' }}>
      <div className={styles['container']}>
        <h2 className={styles['section-title']}>{t(language, 'choose_region')}</h2>
        <div className={styles['regions-grid']} id="regionsGrid">
          {REGIONS.map((regionId: RegionId) => {
            const name = regionTranslations[language][regionId];
            const desc = regionDescriptions[language][regionId];
            return (
              <div key={regionId} className={styles['region-card']} data-region={regionId} onClick={() => navigate(`/regions/${regionId}`)}>
                <img
                  src={`/images/regions/${regionId}.jpg`}
                  className={styles['card-image']}
                  alt={name}
                  onError={(e) => {
                    e.currentTarget.src = `data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22400%22 height=%22200%22><rect fill=%22%23CD853F%22 width=%22400%22 height=%22200%22/><text x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22white%22 font-size=%2224%22>${encodeURIComponent(name)}</text></svg>`;
                  }}
                />
                <div className={styles['card-content']}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <h3 className={styles['card-title']} style={{ marginBottom: 0 }}>{name}</h3>
                  </div>
                  <p className={styles['card-description']}>{desc}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
