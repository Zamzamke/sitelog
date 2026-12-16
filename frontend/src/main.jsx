import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { getToken, setToken } from "./api";
import Layout from "./components/Layout";
import Alerts from "./pages/Alerts";
import Ask from "./pages/Ask";
import Issues from "./pages/Issues";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Review from "./pages/Review";
import SiteDetail from "./pages/SiteDetail";
import Summaries from "./pages/Summaries";
import "./styles.css";

function App() {
  const [token, setTok] = useState(getToken());
  useEffect(() => {
    const out = () => setTok(null);
    window.addEventListener("sitelog:logout", out);
    return () => window.removeEventListener("sitelog:logout", out);
  }, []);

  if (!token) return <Login onLogin={setTok} />;
  const logout = () => { setToken(null); setTok(null); };

  return (
    <Routes>
      <Route element={<Layout onLogout={logout} />}>
        <Route index element={<Overview />} />
        <Route path="sites/:id" element={<SiteDetail />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="review" element={<Review />} />
        <Route path="issues" element={<Issues />} />
        <Route path="summaries" element={<Summaries />} />
        <Route path="ask" element={<Ask />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>
);
