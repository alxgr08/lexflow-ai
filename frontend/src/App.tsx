import { lazy, Suspense, type ReactNode } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth/AuthContext'
import Layout from './components/Layout'
import { ToastProvider } from './components/Toast'
import { Spinner } from './components/ui'
import ActivityPage from './pages/ActivityPage'
import AuthPage from './pages/AuthPage'
import ClassificationPage from './pages/ClassificationPage'
import DocumentDetailPage from './pages/DocumentDetailPage'
import DocumentsPage from './pages/DocumentsPage'

// Recharts is only needed on the dashboard: load it on demand.
const DashboardPage = lazy(() => import('./pages/DashboardPage'))

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner label="Verificando sesión…" />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return children
}

export default function App() {
  return (
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<AuthPage mode="login" />} />
            <Route path="/registro" element={<AuthPage mode="register" />} />
            <Route
              element={
                <RequireAuth>
                  <Layout />
                </RequireAuth>
              }
            >
              <Route
                path="/dashboard"
                element={
                  <Suspense fallback={<Spinner />}>
                    <DashboardPage />
                  </Suspense>
                }
              />
              <Route path="/documentos" element={<DocumentsPage />} />
              <Route path="/documentos/:id" element={<DocumentDetailPage />} />
              <Route path="/clasificacion" element={<ClassificationPage />} />
              <Route path="/actividad" element={<ActivityPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  )
}
