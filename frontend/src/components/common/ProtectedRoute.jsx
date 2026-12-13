import { Navigate } from "react-router-dom";
import { useAuth } from "../../context/index.js";
import LoadingState from "./LoadingState.jsx";

export default function ProtectedRoute({ children, requireRole }) {
  const { isAuthenticated, loading, staffMemberships, adminMemberships } =
    useAuth();

  if (loading) {
    return <LoadingState message="Checking authentication..." />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (requireRole === "staff" && staffMemberships.length === 0) {
    return <Navigate to="/customer" replace />;
  }

  if (requireRole === "admin" && adminMemberships.length === 0) {
    return <Navigate to="/customer" replace />;
  }

  return children;
}
