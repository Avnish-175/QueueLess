import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/index.js";

export default function DashboardLayout({ children }) {
  const { user, staffMemberships, adminMemberships, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const navItems = [
    { to: "/customer", label: "Customer Portal" },
    ...(staffMemberships.length > 0
      ? [{ to: "/staff", label: "Staff Console" }]
      : []),
    ...(adminMemberships.length > 0
      ? [{ to: "/admin", label: "Admin Portal" }]
      : []),
    { to: "/assistant", label: "AI Assistant" },
  ];

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="max-w-6xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-6">
            <Link to="/customer" className="font-bold text-slate-900 tracking-tight">
              QueueLess
            </Link>
            <nav className="flex flex-wrap items-center gap-1 sm:gap-2">
              {navItems.map((item) => {
                const active = location.pathname.startsWith(item.to);
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                      active
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-3 text-sm">
            {user && (
              <span className="text-slate-600 hidden sm:inline">
                {user.full_name}
              </span>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6">
        {children}
      </main>
    </div>
  );
}
