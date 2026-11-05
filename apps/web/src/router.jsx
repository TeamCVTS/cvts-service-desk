import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./state/useAuth";
import ProtectedRoute from "./components/layout/ProtectedRoute";
import AppLayout from "./components/layout/AppLayout";
import LoginPage from "./pages/LoginPage";
import CustomersPage from "./pages/admin/CustomersPage";
import TicketsPage from "./pages/tickets/TicketsPage";
import TicketDetailPage from "./pages/tickets/TicketDetailPage";
import PortalHomePage from "./pages/portal/PortalHomePage";
import PortalTicketsPage from "./pages/portal/PortalTicketsPage";
import PortalNewTicketPage from "./pages/portal/PortalNewTicketPage";
import PortalTicketDetailPage from "./pages/portal/PortalTicketDetailPage";

export default function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        {/* ---- Agent / staff routes ---- */}
        <Route
          path="/tickets"
          element={
            <ProtectedRoute>
              <AppLayout>
                <TicketsPage />
              </AppLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/tickets/:ticketId"
          element={
            <ProtectedRoute>
              <AppLayout>
                <TicketDetailPage />
              </AppLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin/customers"
          element={
            <ProtectedRoute>
              <AppLayout>
                <CustomersPage />
              </AppLayout>
            </ProtectedRoute>
          }
        />

        {/* ---- Requester / portal routes ---- */}
        <Route
          path="/portal"
          element={
            <ProtectedRoute>
              <AppLayout>
                <PortalHomePage />
              </AppLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/portal/tickets"
          element={
            <ProtectedRoute>
              <AppLayout>
                <PortalTicketsPage />
              </AppLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/portal/new"
          element={
            <ProtectedRoute>
              <AppLayout>
                <PortalNewTicketPage />
              </AppLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/portal/tickets/:ticketId"
          element={
            <ProtectedRoute>
              <AppLayout>
                <PortalTicketDetailPage />
              </AppLayout>
            </ProtectedRoute>
          }
        />

        {/* ---- Root + fallback ---- */}
        <Route path="/" element={<RootRedirect />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

function RootRedirect() {
  const { isAuthenticated, isRequester, me } = useAuth();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (!me) return null;
  return <Navigate to={isRequester ? "/portal" : "/tickets"} replace />;
}