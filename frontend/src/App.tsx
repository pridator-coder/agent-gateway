import { Link, Route, Routes } from "react-router";
import { Layout } from "./components/Layout";
import { RequireAuth } from "./components/RequireAuth";
import { ApprovalQueue } from "./pages/ApprovalQueue";
import { LiveFeed } from "./pages/LiveFeed";
import { LoginPage } from "./pages/LoginPage";
import { MetricsPage } from "./pages/MetricsPage";
import { PolicyEditor } from "./pages/PolicyEditor";
import { PolicyList } from "./pages/PolicyList";
import { SessionDetail } from "./pages/SessionDetail";

function NotFound() {
  return (
    <p>
      There’s no page here. <Link to="/" className="text-sky-700 hover:underline">Go to the live feed</Link>.
    </p>
  );
}

// Routes nest: every child renders inside Layout's <Outlet />, and the whole
// Layout sits inside RequireAuth, so every page but /login needs a login.
export default function App() {
  return (
    <Routes>
      <Route path="login" element={<LoginPage />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<LiveFeed />} />
        <Route path="approvals" element={<ApprovalQueue />} />
        <Route path="policies" element={<PolicyList />} />
        <Route path="policies/new" element={<PolicyEditor />} />
        <Route path="policies/:policyId" element={<PolicyEditor />} />
        <Route path="sessions/:sessionId" element={<SessionDetail />} />
        <Route path="metrics" element={<MetricsPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}