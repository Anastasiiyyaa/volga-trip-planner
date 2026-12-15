import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

interface FavoritesContextValue {
  favorites: string[];
  favoriteRoutes: string[];
  toggleFavorite: (id: string) => boolean;
  toggleFavoriteRoute: (id: string) => boolean;
  isFavorite: (id: string) => boolean;
  isFavoriteRoute: (id: string) => boolean;
}

const FavoritesContext = createContext<FavoritesContextValue | undefined>(undefined);

function readList(key: string): string[] {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      return parsed.filter((item): item is string => typeof item === 'string');
    }
    return [];
  } catch {
    return [];
  }
}

export function FavoritesProvider({ children }: { children: ReactNode }) {
  const [favorites, setFavorites] = useState<string[]>(() => readList('favorites'));
  const [favoriteRoutes, setFavoriteRoutes] = useState<string[]>(() => readList('favoriteRoutes'));

  useEffect(() => {
    localStorage.setItem('favorites', JSON.stringify(favorites));
  }, [favorites]);

  useEffect(() => {
    localStorage.setItem('favoriteRoutes', JSON.stringify(favoriteRoutes));
  }, [favoriteRoutes]);

  const value = useMemo<FavoritesContextValue>(() => ({
    favorites,
    favoriteRoutes,
    toggleFavorite: (id: string) => {
      const exists = favorites.includes(id);
      setFavorites((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
      return !exists;
    },
    toggleFavoriteRoute: (id: string) => {
      const exists = favoriteRoutes.includes(id);
      setFavoriteRoutes((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
      return !exists;
    },
    isFavorite: (id: string) => favorites.includes(id),
    isFavoriteRoute: (id: string) => favoriteRoutes.includes(id),
  }), [favorites, favoriteRoutes]);

  return <FavoritesContext.Provider value={value}>{children}</FavoritesContext.Provider>;
}

export function useFavorites(): FavoritesContextValue {
  const ctx = useContext(FavoritesContext);
  if (!ctx) throw new Error('useFavorites must be used within FavoritesProvider');
  return ctx;
}
