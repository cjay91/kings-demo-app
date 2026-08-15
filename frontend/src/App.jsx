import { Route, Routes } from "react-router";
import "./App.css";
import { CallPage } from "./pages/CallPage";
import { Dashboard } from "./pages/Dashboard";

function App() {
  return (
    <Routes>
      <Route path="/" element={<CallPage />} />
      <Route path="/dashboard" element={<Dashboard />} />
    </Routes>
  );
}

export default App;
