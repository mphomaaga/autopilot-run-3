import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import RequireAuth from "./auth/RequireAuth";
import Layout from "./components/Layout";
import Settings from "./screens/account/Settings";
import SignIn from "./screens/account/SignIn";
import Home from "./screens/home/Home";
import Week from "./screens/home/Week";
import AddDrink from "./screens/log/AddDrink";
import History from "./screens/log/History";
import LogDrink from "./screens/log/LogDrink";
import Favourites from "./screens/social/Favourites";
import Friends from "./screens/social/Friends";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/signin" element={<SignIn />} />
          <Route element={<RequireAuth />}>
            <Route element={<Layout />}>
              <Route path="/" element={<Home />} />
              <Route path="/week" element={<Week />} />
              <Route path="/log" element={<LogDrink />} />
              <Route path="/drinks/new" element={<AddDrink />} />
              <Route path="/history" element={<History />} />
              <Route path="/favourites" element={<Favourites />} />
              <Route path="/friends" element={<Friends />} />
              <Route path="/settings" element={<Settings />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
