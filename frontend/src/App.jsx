import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import CitizenPortal from './pages/CitizenPortal'
import StaffView from './pages/StaffView'
import AdminDashboard from './pages/AdminDashboard'
import RiskMapPage from './pages/RiskMapPage'
import PriorityListPage from './pages/PriorityListPage'
import ComplaintsPage from './pages/ComplaintsPage'
import AssetRegistryPage from './pages/AssetRegistryPage'
import AssetDetailPage from './pages/AssetDetailPage'
import AnalyticsPage from './pages/AnalyticsPage'
import SuperAdminPage from './pages/SuperAdminPage'

function Protected({ children }) {
  const { user, loading } = useAuth()
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">
        Loading CivicPredict...
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  return children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/citizen" element={<Protected><CitizenPortal /></Protected>} />
          <Route path="/staff" element={<Protected><StaffView /></Protected>} />
          <Route path="/dashboard" element={<Protected><AdminDashboard /></Protected>} />
          <Route path="/risk-map" element={<Protected><RiskMapPage /></Protected>} />
          <Route path="/priority" element={<Protected><PriorityListPage /></Protected>} />
          <Route path="/complaints" element={<Protected><ComplaintsPage /></Protected>} />
          <Route path="/assets" element={<Protected><AssetRegistryPage /></Protected>} />
          <Route path="/assets/:id" element={<Protected><AssetDetailPage /></Protected>} />
          <Route path="/analytics" element={<Protected><AnalyticsPage /></Protected>} />
          <Route path="/admin" element={<Protected><SuperAdminPage /></Protected>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
