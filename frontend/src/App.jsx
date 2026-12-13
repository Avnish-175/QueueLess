import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { AssistantPage } from "./pages/index.js";

function HomePlaceholder() {
  return (
    <main className="max-w-3xl mx-auto px-4 py-12 text-center space-y-3">
      <h1 className="text-3xl font-bold tracking-tight text-slate-900">
        QueueLess
      </h1>
      <p className="text-slate-600">
        AI-powered smart queue management system.
      </p>
      <div className="pt-2">
        <Link
          to="/assistant"
          className="inline-block px-4 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium hover:bg-slate-800"
        >
          Open AI Assistant
        </Link>
      </div>
    </main>
  );
}

export default function App() {
  const getToken = () => localStorage.getItem("access_token");

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
        <nav className="bg-white border-b border-slate-200 px-4 py-3">
          <div className="max-w-5xl mx-auto flex items-center justify-between">
            <Link to="/" className="font-bold text-slate-900 tracking-tight">
              QueueLess
            </Link>
            <div className="flex items-center gap-4 text-sm font-medium">
              <Link to="/" className="text-slate-600 hover:text-slate-900">
                Home
              </Link>
              <Link
                to="/assistant"
                className="text-slate-600 hover:text-slate-900"
              >
                Assistant
              </Link>
            </div>
          </div>
        </nav>

        <div className="flex-1">
          <Routes>
            <Route path="/" element={<HomePlaceholder />} />
            <Route
              path="/assistant"
              element={<AssistantPage getToken={getToken} />}
            />
          </Routes>
        </div>
      </div>
    </BrowserRouter>
  );
}
