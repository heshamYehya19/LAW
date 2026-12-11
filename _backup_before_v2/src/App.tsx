import { useRoute } from './lib/route';
import { Layout } from './components/Layout';
import { Home } from './pages/Home';
import { AnswerPage } from './pages/AnswerPage';
import { AboutPage, DataPage, HistoryPage, SourcesPage } from './pages/OtherPages';

export default function App() {
  const route = useRoute();
  return (
    <Layout route={route}>
      {route.name === 'home' && <Home />}
      {route.name === 'answer' && <AnswerPage key={route.q + (route.topic ?? '')} q={route.q} topic={route.topic} />}
      {route.name === 'sources' && <SourcesPage />}
      {route.name === 'history' && <HistoryPage />}
      {route.name === 'about' && <AboutPage />}
      {route.name === 'data' && <DataPage />}
    </Layout>
  );
}
