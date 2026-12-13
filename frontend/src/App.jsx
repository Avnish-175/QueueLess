import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute from "./components/common/ProtectedRoute.jsx";
import { AuthProvider, useAuth } from "./context/index.js";
import { DashboardLayout } from "./layouts/index.js";
import {
  AdminDashboardPage,
  AssistantPage,
  CustomerDashboardPage,
  LoginPage,
  RegisterPage,
  StaffDashboardPage,
  TokenDetailPage,
} from "./pages/index.js";

function AssistantRoute() {
  const { getToken } = useAuth();
  return (
    <ProtectedRoute>
      <DashboardLayout>
        <AssistantPage getToken={getToken} />
      </DashboardLayout>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route
            path="/customer"
            element={
              <ProtectedRoute>
                <DashboardLayout>
                  <CustomerDashboardPage />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />
          <Route
            path="/customer/tokens/:tokenId"
            element={
              <ProtectedRoute>
                <DashboardLayout>
                  <TokenDetailPage />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route
            path="/staff"
            element={
              <ProtectedRoute requireRole="staff">
                <DashboardLayout>
                  <StaffDashboardPage />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route
            path="/admin"
            element={
              <ProtectedRoute requireRole="admin">
                <DashboardLayout>
                  <AdminDashboardPage />
                </DashboardLayout>
              </ProtectedRoute>
            }
          />

          <Route path="/assistant" element={<AssistantRoute />} />
          <Route path="*" element={<Navigate to="/customer" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
