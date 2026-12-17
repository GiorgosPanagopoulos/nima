import { Navigate, Route, Routes } from "react-router";
import Layout from "./components/Layout";
import AiTransparency from "./pages/AiTransparency";
import Ask from "./pages/Ask";
import BriefingDetail from "./pages/BriefingDetail";
import BriefingsList from "./pages/BriefingsList";
import Generate from "./pages/Generate";
import NotFound from "./pages/NotFound";
import Sources from "./pages/Sources";
import Topics from "./pages/Topics";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/briefings" replace />} />
        <Route path="briefings" element={<BriefingsList />} />
        <Route path="briefings/:id" element={<BriefingDetail />} />
        <Route path="ask" element={<Ask />} />
        <Route path="new" element={<Generate />} />
        <Route path="sources" element={<Sources />} />
        <Route path="topics" element={<Topics />} />
        <Route path="ai" element={<AiTransparency />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
