import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "./AuthContext";

/** Sends signed-out users to /signin. Wraps every route except /signin. */
export default function RequireAuth() {
  const { user, loading } = useAuth();
  if (loading) return <p style={{ padding: 16 }}>Loading...</p>;
  if (!user) return <Navigate to="/signin" replace />;
  return <Outlet />;
}
