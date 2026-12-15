import { useEffect, useRef, useState } from 'react';
import { getCivilizations } from '../api/civilizations';
import { CivilizationCard } from '../components/CivilizationCard';
import { Loading } from '../components/Loading';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { t } from '../utils/i18n';
import type { Civilization } from '../types';
import styles from '../styles/app.module.css';

export function CivilizationsPage() {
  const { language } = useLanguage();
  const { openCivilization } = useModal();
  const sectionRef = useRef<HTMLElement | null>(null);
  const [items, setItems] = useState<Civilization[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useSectionBackground(sectionRef, '/images/civ.jpg');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getCivilizations(language)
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
  }, [language]);

  return (
    <section id="civilizations" className={`${styles['section']} ${styles['content-section']}`} ref={sectionRef} style={{ display: 'block' }}>
      <div className={styles['container']}>
        <h2 className={styles['section-title']}>{t(language, 'civilizations_history')}</h2>
        <div className={styles['civilizations-grid']} id="civilizationsGrid">
          {loading ? <Loading /> : null}
          {!loading && error ? <p className={styles['text-center']}>{error}</p> : null}
          {!loading && !error ? items.map((civ) => <CivilizationCard key={civ.id} civ={civ} onOpen={openCivilization} />) : null}
        </div>
      </div>
    </section>
  );
}
