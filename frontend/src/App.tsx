import { Navigate, Outlet, Route, Routes } from "react-router";
import Layout from "./components/Layout";
import { Loading } from "./components/Status";
import { useAuth } from "./lib/auth";
import AiTransparency from "./pages/AiTransparency";
import Ask from "./pages/Ask";
import BriefingDetail from "./pages/BriefingDetail";
import BriefingsList from "./pages/BriefingsList";
import Following from "./pages/Following";
import Generate from "./pages/Generate";
import { Login, LoginVerify } from "./pages/Login";
import NotFound from "./pages/NotFound";
import Settings from "./pages/Settings";

/** With accounts on, everything but the login link page needs a session. */
function RequireAuth() {
  const { loading, enabled, user } = useAuth();
  if (loading) return <div className="flex min-h-dvh items-center justify-center"><Loading /></div>;
  return enabled && !user ? <Login /> : <Outlet />;
}

export default function App() {
  return (
    <Routes>
      <Route path="login/verify" element={<LoginVerify />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<Navigate to="/briefings" replace />} />
          <Route path="briefings" element={<BriefingsList />} />
          <Route path="briefings/:id" element={<BriefingDetail />} />
          <Route path="ask" element={<Ask />} />
          <Route path="new" element={<Generate />} />
          <Route path="settings" element={<Navigate to="/settings/topics" replace />} />
          <Route path="settings/:tab" element={<Settings />} />
          <Route path="topics" element={<Navigate to="/settings/topics" replace />} />
          <Route path="sources" element={<Navigate to="/settings/sources" replace />} />
          <Route path="notifications" element={<Navigate to="/settings/notifications" replace />} />
          <Route path="ai" element={<AiTransparency />} />
          <Route path="following" element={<Following />} />
          <Route path="account" element={<Navigate to="/settings/account" replace />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
