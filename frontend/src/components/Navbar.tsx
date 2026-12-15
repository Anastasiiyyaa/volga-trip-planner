import { useEffect, useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { useLanguage } from '../hooks/useLanguage';
import { t } from '../utils/i18n';
import type { Language } from '../types';
import styles from '../styles/app.module.css';

const navItems = [
  { to: '/', key: 'home', end: true },
  { to: '/regions', key: 'regions', end: false },
  { to: '/routes', key: 'routes', end: false },
  { to: '/civilizations', key: 'civilizations', end: false },
  { to: '/favorites', key: 'favorites', end: false },
];

export function Navbar() {
  const { language, setLanguage } = useLanguage();
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 50);
    window.addEventListener('scroll', onScroll);
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target.closest(`.${styles['nav-links']}`) && !target.closest(`.${styles['mobile-menu-btn']}`)) {
        setMobileOpen(false);
      }
    };
    document.addEventListener('click', onDocClick);
    return () => document.removeEventListener('click', onDocClick);
  }, []);

  const onLanguageChange = (value: string) => {
    if (value === 'ru' || value === 'en' || value === 'de') {
      setLanguage(value as Language);
    }
  };

  return (
    <nav className={`${styles['navbar']} ${scrolled ? styles['scrolled'] : ''}`} id="navbar">
      <div className={styles['container']}>
        <div className={styles['nav-content']}>
          <div className={styles['logo']}>
            <img
              src="/images/logo.png"
              alt="Логотип"
              className={styles['logo-img']}
              onError={(e) => {
                const img = e.currentTarget;
                img.outerHTML =
                  '<svg width="80" height="80" viewBox="0 0 80 80" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M20 2L4 10V18C4 27 11 34.5 20 37C29 34.5 36 27 36 18V10L20 2Z" stroke="currentColor" stroke-width="2" fill="none"/><path d="M20 10L13 13.5V19C13 23 16 26.5 20 28C24 26.5 27 23 27 19V13.5L20 10Z" fill="currentColor"/></svg>';
              }}
            />
            <span className={styles['logo-text']}>Историческое Поволжье</span>
          </div>

          <div className={`${styles['nav-links']} ${mobileOpen ? styles['mobile-open'] : ''}`}>
            {navItems.map((item) => (
              <NavLink
                key={item.key}
                to={item.to}
                end={item.end}
                className={({ isActive }) => `${styles['nav-link']} ${isActive ? styles['active'] : ''}`}
                data-section={item.key}
                data-i18n={item.key}
                onClick={() => setMobileOpen(false)}
              >
                {t(language, item.key)}
              </NavLink>
            ))}
          </div>

          <div className={styles['nav-actions']}>
            <select
              id="languageSelect"
              className={styles['language-select']}
              value={language}
              onChange={(e) => onLanguageChange(e.target.value)}
            >
              <option value="ru">🇷🇺 Русский</option>
              <option value="en">🇬🇧 English</option>
              <option value="de">🇩🇪 Deutsch</option>
            </select>
            <button
              className={styles['mobile-menu-btn']}
              id="mobileMenuBtn"
              onClick={(e) => {
                e.stopPropagation();
                setMobileOpen((v) => !v);
              }}
              aria-label="Menu"
              type="button"
            >
              <span></span>
              <span></span>
              <span></span>
            </button>
          </div>
        </div>
      </div>
    </nav>
  );
}
