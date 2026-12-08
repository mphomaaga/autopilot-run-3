import { Link, NavLink, Outlet } from "react-router-dom";
import styles from "./Layout.module.css";

const TABS = [
  { to: "/", label: "Home", end: true },
  { to: "/log", label: "Log", end: false },
  { to: "/history", label: "My log", end: false },
  { to: "/favourites", label: "Favourites", end: false },
  { to: "/friends", label: "Friends", end: false },
];

/** Header with a link to Settings, the page, and the bottom bar. */
export default function Layout() {
  return (
    <div className={styles.shell}>
      <header className={styles.header}>
        <Link to="/" className={styles.title}>
          Caffeine tracker
        </Link>
        <Link to="/settings" className={styles.settings}>
          Settings
        </Link>
      </header>
      <main className={styles.main}>
        <Outlet />
      </main>
      <nav className={styles.nav} aria-label="Main">
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) => (isActive ? `${styles.tab} ${styles.active}` : styles.tab)}
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
