import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';
import type { GeneratedRoute } from '../types';

type ModalState =
  | { type: 'none' }
  | { type: 'attraction'; id: string }
  | { type: 'route'; id: string }
  | { type: 'civilization'; id: string }
  | { type: 'nearby' }
  | { type: 'generateRoute' }
  | { type: 'question' }
  | { type: 'generatedRoute'; route: GeneratedRoute };

interface ModalContextValue {
  modal: ModalState;
  openAttraction: (id: string) => void;
  openRoute: (id: string) => void;
  openCivilization: (id: string) => void;
  openNearby: () => void;
  openGenerateRoute: () => void;
  openQuestion: () => void;
  openGeneratedRoute: (route: GeneratedRoute) => void;
  closeModal: () => void;
}

const ModalContext = createContext<ModalContextValue | undefined>(undefined);

export function ModalProvider({ children }: { children: ReactNode }) {
  const [modal, setModal] = useState<ModalState>({ type: 'none' });

  const value = useMemo<ModalContextValue>(() => ({
    modal,
    openAttraction: (id: string) => setModal({ type: 'attraction', id }),
    openRoute: (id: string) => setModal({ type: 'route', id }),
    openCivilization: (id: string) => setModal({ type: 'civilization', id }),
    openNearby: () => setModal({ type: 'nearby' }),
    openGenerateRoute: () => setModal({ type: 'generateRoute' }),
    openQuestion: () => setModal({ type: 'question' }),
    openGeneratedRoute: (route: GeneratedRoute) => setModal({ type: 'generatedRoute', route }),
    closeModal: () => setModal({ type: 'none' }),
  }), [modal]);

  return <ModalContext.Provider value={value}>{children}</ModalContext.Provider>;
}

export function useModal(): ModalContextValue {
  const ctx = useContext(ModalContext);
  if (!ctx) throw new Error('useModal must be used within ModalProvider');
  return ctx;
}
