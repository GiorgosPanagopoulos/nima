import { Navigate, Route, Routes } from "react-router";
import Layout from "./components/Layout";
import AiTransparency from "./pages/AiTransparency";
import Ask from "./pages/Ask";
import BriefingDetail from "./pages/BriefingDetail";
import BriefingsList from "./pages/BriefingsList";
import Following from "./pages/Following";
import Generate from "./pages/Generate";
import NotFound from "./pages/NotFound";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <Routes>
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
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
