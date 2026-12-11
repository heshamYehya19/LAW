import { lazy, Suspense } from 'react';
import { useRoute } from './lib/route';
import { Layout } from './components/Layout';
import { ToastProvider, Skeleton } from './components/ui';
import { Home } from './pages/Home';

const AnswerPage = lazy(() => import('./pages/AnswerPage').then((m) => ({ default: m.AnswerPage })));
const AssistantPage = lazy(() => import('./pages/Assistant').then((m) => ({ default: m.AssistantPage })));
const SimulatorPage = lazy(() => import('./pages/Simulator').then((m) => ({ default: m.SimulatorPage })));
const ExplorerPage = lazy(() => import('./pages/Explorer').then((m) => ({ default: m.ExplorerPage })));
const GraphPage = lazy(() => import('./pages/Graph').then((m) => ({ default: m.GraphPage })));
const ComparePage = lazy(() => import('./pages/Compare').then((m) => ({ default: m.ComparePage })));
const ReportsPage = lazy(() => import('./pages/Reports').then((m) => ({ default: m.ReportsPage })));
const HowPage = lazy(() => import('./pages/Info').then((m) => ({ default: m.HowPage })));
const FaqPage = lazy(() => import('./pages/Info').then((m) => ({ default: m.FaqPage })));
const DisclaimerPage = lazy(() => import('./pages/Info').then((m) => ({ default: m.DisclaimerPage })));
const AboutPage = lazy(() => import('./pages/OtherPages').then((m) => ({ default: m.AboutPage })));
const DataPage = lazy(() => import('./pages/OtherPages').then((m) => ({ default: m.DataPage })));
const HistoryPage = lazy(() => import('./pages/OtherPages').then((m) => ({ default: m.HistoryPage })));

export default function App() {
  const route = useRoute();
  return (
    <ToastProvider>
      <Layout route={route}>
        <Suspense fallback={<div className="max-w-6xl mx-auto p-10"><Skeleton lines={6} /></div>}>
          {route.name === 'home' && <Home />}
          {route.name === 'answer' && <AnswerPage key={route.q + (route.topic ?? '')} q={route.q} topic={route.topic} />}
          {route.name === 'assistant' && <AssistantPage initial={route.q} />}
          {route.name === 'simulator' && <SimulatorPage />}
          {route.name === 'explorer' && <ExplorerPage id={route.id} />}
          {route.name === 'graph' && <GraphPage />}
          {route.name === 'compare' && <ComparePage />}
          {route.name === 'reports' && <ReportsPage />}
          {route.name === 'history' && <HistoryPage />}
          {route.name === 'about' && <AboutPage />}
          {route.name === 'how' && <HowPage />}
          {route.name === 'faq' && <FaqPage />}
          {route.name === 'disclaimer' && <DisclaimerPage />}
          {route.name === 'data' && <DataPage />}
        </Suspense>
      </Layout>
    </ToastProvider>
  );
}
