import { lazy, Suspense } from "react";
import { useRoute } from "./routes";
import "./index.css";
const LandingPage = lazy(() => import("./components/landing/LandingPage").then((m) => ({default:m.LandingPage})));
const LoginPage = lazy(() => import("./components/login/LoginPage").then((m) => ({default:m.LoginPage})));
const QuickAnalyzerPage = lazy(() => import("./components/landing/QuickAnalyzerPage").then((m) => ({default:m.QuickAnalyzerPage})));
const WorkspaceApp = lazy(() => import("./WorkspaceApp"));
export default function App() {
  const route = useRoute();
  return <Suspense fallback={<p role="status">Loading StatiFy…</p>}>
    {route.page === "landing" ? <LandingPage section={route.section} /> : route.page === "login" ? <LoginPage /> : route.page === "quick-analyzer" ? <QuickAnalyzerPage /> : <WorkspaceApp route={route} />}
  </Suspense>;
}
