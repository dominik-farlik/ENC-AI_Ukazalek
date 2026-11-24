import { Link, Route, Routes } from 'react-router-dom'
import Profiles from './pages/Profiles.jsx'
import Workspace from './pages/Workspace.jsx'
import ExercisePage from './pages/Exercise.jsx'

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="logo">👉 Ukazálek</Link>
        <span className="tagline">Učení po malých krocích</span>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Profiles />} />
          <Route path="/child/:childId" element={<Workspace />} />
          <Route path="/exercise/:exerciseId" element={<ExercisePage />} />
          <Route path="*" element={<p>Stránka nenalezena. <Link to="/">Zpět</Link></p>} />
        </Routes>
      </main>
    </div>
  )
}
