import { Navigate, Route, Routes, useParams } from "react-router-dom";

import ProtectedRoute from "./components/ProtectedRoute";
import Codex from "./pages/Codex";
import CodexBreedDetails from "./pages/CodexBreedDetails";
import Login from "./pages/Login";
import LoginForm from "./pages/LoginForm";
import Notifications from "./pages/Notifications";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Animals from "./pages/Animals";
import AnimalDetail from "./pages/AnimalDetail";
import AnimalHistory from "./pages/AnimalHistory";
import EditAnimal from "./pages/EditAnimal";
import Catch from "./pages/Catch";
import Moderation from "./pages/Moderation";
import MySightings from "./pages/MySightings";
import Profile from "./pages/Profile";
import Recover from "./pages/Recover";
import Settings from "./pages/Settings";
import Shop from "./pages/Shop";

// Keeps old links and bookmarks to the sighting form working.
function OldReportLink() {
  const { animalId } = useParams();
  return <Navigate to={animalId ? `/catch/${animalId}` : "/catch"} replace />;
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Login />} />
      <Route path="/login" element={<LoginForm />} />
      <Route path="/login-form" element={<LoginForm />} />
      <Route path="/register" element={<Register />} />
      <Route path="/recover" element={<Recover />} />
      <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
      <Route path="/animals" element={<ProtectedRoute><Animals /></ProtectedRoute>} />
      <Route path="/animals/new" element={<OldReportLink />} />
      <Route path="/animals/:animalId" element={<ProtectedRoute><AnimalDetail /></ProtectedRoute>} />
      <Route path="/animals/:animalId/edit" element={<ProtectedRoute><EditAnimal /></ProtectedRoute>} />
      <Route path="/animals/:animalId/history" element={<ProtectedRoute><AnimalHistory /></ProtectedRoute>} />
      <Route path="/catch" element={<ProtectedRoute><Catch /></ProtectedRoute>} />
      <Route path="/catch/:animalId" element={<ProtectedRoute><Catch /></ProtectedRoute>} />
      <Route path="/report" element={<OldReportLink />} />
      <Route path="/report/:animalId" element={<OldReportLink />} />
      <Route path="/codex" element={<ProtectedRoute><Codex /></ProtectedRoute>} />
      <Route path="/codex/bestiary" element={<ProtectedRoute><Codex /></ProtectedRoute>} />
      <Route path="/codex/bestiary/:category" element={<ProtectedRoute><Codex /></ProtectedRoute>} />
      <Route path="/codex/bestiary/:category/:breedId" element={<ProtectedRoute><CodexBreedDetails /></ProtectedRoute>} />
      <Route path="/codex/animals" element={<ProtectedRoute><Codex /></ProtectedRoute>} />
      <Route path="/codex/achievements" element={<ProtectedRoute><Codex /></ProtectedRoute>} />
      <Route path="/achievements" element={<Navigate to="/codex/achievements" replace />} />
      <Route path="/notifications" element={<ProtectedRoute><Notifications /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
      <Route path="/my-sightings" element={<ProtectedRoute><MySightings /></ProtectedRoute>} />
      <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
      <Route path="/shop" element={<ProtectedRoute><Shop /></ProtectedRoute>} />
      <Route path="/moderation" element={<ProtectedRoute><Moderation /></ProtectedRoute>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
