import { Link, Route, Routes } from "react-router";
import { Layout } from "./components/Layout";
import { ApprovalQueue } from "./pages/ApprovalQueue";
import { LiveFeed } from "./pages/LiveFeed";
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

// Routes nest: every child renders inside Layout's <Outlet />.
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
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