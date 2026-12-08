import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { useAuth, homeFor } from "./state/useAuth";
import RequireArea from "./components/layout/RequireArea";
import Shell from "./components/layout/Shell";
import { Spinner } from "./components/ui";
import LoginPage from "./pages/LoginPage";
import AssistantPage from "./pages/agent/AssistantPage";

const AdminOverview = lazy(() => import("./pages/admin/OverviewPage"));
const UsersPage = lazy(() => import("./pages/admin/UsersPage"));
const CustomersPage = lazy(() => import("./pages/admin/CustomersPage"));
const GroupsPage = lazy(() => import("./pages/admin/GroupsPage"));
const CataloguePage = lazy(() => import("./pages/admin/CataloguePage"));
const SlaPage = lazy(() => import("./pages/admin/SlaPage"));
const AuditPage = lazy(() => import("./pages/admin/AuditPage"));
const ReportsPage = lazy(() => import("./pages/admin/ReportsPage"));
const ServicesPage = lazy(() => import("./pages/admin/ServicesPage"));
const ChangesPage = lazy(() => import("./pages/admin/ChangesPage"));
const NewChangePage = lazy(() => import("./pages/admin/NewChangePage"));
const ChangeDetailPage = lazy(() => import("./pages/admin/ChangeDetailPage"));
const KnowledgeListPage = lazy(() => import("./pages/admin/KnowledgeListPage"));
const KnowledgeEditorPage = lazy(() => import("./pages/admin/KnowledgeEditorPage"));
const PriorityMatrixPage = lazy(() => import("./pages/admin/PriorityMatrixPage"));
const KnowledgeBrowsePage = lazy(() => import("./pages/portal/KnowledgeBrowsePage"));
const KnowledgeArticlePage = lazy(() => import("./pages/portal/KnowledgeArticlePage"));
const ForgotPasswordPage = lazy(() => import("./pages/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("./pages/ResetPasswordPage"));

const AgentDashboard = lazy(() => import("./pages/agent/DashboardPage"));
const AgentTickets = lazy(() => import("./pages/agent/TicketsPage"));
const AgentTicketDetail = lazy(() => import("./pages/agent/TicketDetailPage"));
const AgentRequests = lazy(() => import("./pages/agent/RequestsPage"));

const PortalHome = lazy(() => import("./pages/customer/HomePage"));
const PortalTickets = lazy(() => import("./pages/customer/TicketsPage"));
const PortalNewTicket = lazy(() => import("./pages/customer/NewTicketPage"));
const PortalTicketDetail = lazy(() => import("./pages/customer/TicketDetailPage"));
const PortalRequests = lazy(() => import("./pages/customer/RequestsPage"));
const PortalNewRequest = lazy(() => import("./pages/customer/NewRequestPage"));

const RequestDetail = lazy(() => import("./pages/shared/RequestDetailPage"));

function Landing() {
  const { isAuthenticated, loading, area } = useAuth();
  if (loading) return <Spinner />;
  return <Navigate to={isAuthenticated && area ? homeFor(area) : "/login"} replace />;
}

export default function AppRouter() {
  return (
    <BrowserRouter>
      <Suspense fallback={<Spinner />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/" element={<Landing />} />

        {/* Administrators */}
        <Route element={<RequireArea allow={["admin"]} />}>
          <Route path="/admin" element={<Shell area="admin" />}>
            <Route index element={<AdminOverview />} />
            <Route path="users" element={<UsersPage />} />
            <Route path="customers" element={<CustomersPage />} />
            <Route path="groups" element={<GroupsPage />} />
            <Route path="catalogue" element={<CataloguePage />} />
            <Route path="sla" element={<SlaPage />} />
            <Route path="audit" element={<AuditPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="services" element={<ServicesPage />} />
            <Route path="changes" element={<ChangesPage />} />
            <Route path="changes/new" element={<NewChangePage />} />
            <Route path="changes/:ticketId" element={<ChangeDetailPage />} />
            <Route path="knowledge" element={<KnowledgeListPage />} />
            <Route path="knowledge/new" element={<KnowledgeEditorPage />} />
            <Route path="knowledge/:articleId" element={<KnowledgeEditorPage />} />
            <Route path="priority-matrix" element={<PriorityMatrixPage />} />
          </Route>
        </Route>

        {/* Agents (administrators may work tickets too; their sidebar stays the admin one) */}
        <Route element={<RequireArea allow={["agent", "admin"]} />}>
          <Route path="/agent" element={<AgentShell />}>
            <Route index element={<AgentDashboard />} />
            <Route path="tickets" element={<AgentTickets />} />
            <Route path="tickets/:id" element={<AgentTicketDetail />} />
            <Route path="requests" element={<AgentRequests />} />
            <Route path="requests/:id" element={<RequestDetail mode="staff" />} />
            <Route path="assistant" element={<AssistantPage />} />
          </Route>
        </Route>

        {/* Customers */}
        <Route element={<RequireArea allow={["customer"]} />}>
          <Route path="/portal" element={<Shell area="customer" />}>
            <Route index element={<PortalHome />} />
            <Route path="tickets" element={<PortalTickets />} />
            <Route path="tickets/new" element={<PortalNewTicket />} />
            <Route path="tickets/:id" element={<PortalTicketDetail />} />
            <Route path="requests" element={<PortalRequests />} />
            <Route path="requests/new/:itemId" element={<PortalNewRequest />} />
            <Route path="requests/:id" element={<RequestDetail mode="customer" />} />
            <Route path="knowledge" element={<KnowledgeBrowsePage />} />
            <Route path="knowledge/:id" element={<KnowledgeArticlePage />} />
          </Route>
        </Route>

        <Route path="*" element={<Landing />} />
      </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

function AgentShell() {
  const { isAdmin } = useAuth();
  return <Shell area={isAdmin ? "admin" : "agent"} />;
}