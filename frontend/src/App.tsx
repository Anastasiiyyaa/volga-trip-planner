import { useEffect } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { Toast } from './components/Toast';
import { FavoritesProvider } from './hooks/useFavorites';
import { LanguageProvider } from './hooks/useLanguage';
import { ModalProvider } from './hooks/useModal';
import { ToastProvider } from './hooks/useToast';
import { AttractionModal } from './modals/AttractionModal';
import { CivilizationModal } from './modals/CivilizationModal';
import { GenerateRouteModal } from './modals/GenerateRouteModal';
import { NearbyModal } from './modals/NearbyModal';
import { QuestionModal } from './modals/QuestionModal';
import { RouteModal } from './modals/RouteModal';
import { CivilizationsPage } from './pages/CivilizationsPage';
import { FavoritesPage } from './pages/FavoritesPage';
import { HomePage } from './pages/HomePage';
import { RegionDetailPage } from './pages/RegionDetailPage';
import { RegionInfoPage } from './pages/RegionInfoPage';
import { RegionsPage } from './pages/RegionsPage';
import { RoutesPage } from './pages/RoutesPage';

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [pathname]);
  return null;
}

function AppRoutes() {
  return (
    <>
      <ScrollToTop />
      <Navbar />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/regions" element={<RegionsPage />} />
        <Route path="/regions/:regionId" element={<RegionDetailPage />} />
        <Route path="/regions/:regionId/info" element={<RegionInfoPage />} />
        <Route path="/routes" element={<RoutesPage />} />
        <Route path="/civilizations" element={<CivilizationsPage />} />
        <Route path="/favorites" element={<FavoritesPage />} />
      </Routes>
      <AttractionModal />
      <RouteModal />
      <CivilizationModal />
      <NearbyModal />
      <GenerateRouteModal />
      <QuestionModal />
      <Toast />
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <LanguageProvider>
        <ToastProvider>
          <FavoritesProvider>
            <ModalProvider>
              <AppRoutes />
            </ModalProvider>
          </FavoritesProvider>
        </ToastProvider>
      </LanguageProvider>
    </BrowserRouter>
  );
}
