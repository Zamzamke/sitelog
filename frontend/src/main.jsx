import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { getToken, setToken } from "./api";
import Layout from "./components/Layout";
import Alerts from "./pages/Alerts";
import Ask from "./pages/Ask";
import { SignIn, SignUp } from "./pages/Auth";
import Issues from "./pages/Issues";
import Landing from "./pages/Landing";
import Overview from "./pages/Overview";
import Review from "./pages/Review";
import Setup from "./pages/Setup";
import SiteDetail from "./pages/SiteDetail";
import Summaries from "./pages/Summaries";
import "./styles.css";

// Public pages: / (landing), /login, /signup. The dashboard lives under /app and needs a sign-in.
function App() {
  const [token, setTok] = useState(getToken());
  const [next, setNext] = useState("/app"); // where to go right after signing in or up
  const onAuth = (t, to = "/app") => { setNext(to); setTok(t); };
  useEffect(() => {
    const out = () => setTok(null);
    window.addEventListener("sitelog:logout", out);
    return () => window.removeEventListener("sitelog:logout", out);
  }, []);
  const logout = () => { setToken(null); setTok(null); };

  return (
    <Routes>
      <Route index element={<Landing signedIn={!!token} />} />
      <Route path="login" element={token ? <Navigate to={next} replace /> : <SignIn onAuth={onAuth} />} />
      <Route path="signup" element={token ? <Navigate to={next} replace /> : <SignUp onAuth={onAuth} />} />
      <Route path="app" element={token ? <Layout onLogout={logout} /> : <RequireSignIn />}>
        <Route index element={<Overview />} />
        <Route path="sites/:id" element={<SiteDetail />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="review" element={<Review />} />
        <Route path="issues" element={<Issues />} />
        <Route path="summaries" element={<Summaries />} />
        <Route path="ask" element={<Ask />} />
        <Route path="setup" element={<Setup />} />
        <Route path="*" element={<Navigate to="/app" replace />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

// Send signed-out visitors to the sign-in page, and back to where they were going afterwards.
function RequireSignIn() {
  const location = useLocation();
  return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
}

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </StrictMode>
);
