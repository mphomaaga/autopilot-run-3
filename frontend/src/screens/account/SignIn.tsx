import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { logIn, signUp } from "../../api/endpoints";
import { useAuth } from "../../auth/AuthContext";
import ErrorMessage from "../../components/ErrorMessage";
import styles from "./Account.module.css";

const USERNAME_RULE = /^[A-Za-z0-9_]{3,30}$/;

type Mode = "signin" | "signup";

export default function SignIn() {
  const { user, setUser } = useAuth();
  const [mode, setMode] = useState<Mode>("signin");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const signingUp = mode === "signup";

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const name = username.trim(); // the password is sent exactly as typed
    if (signingUp) {
      if (!USERNAME_RULE.test(name)) {
        setError("Username must be 3 to 30 letters, digits or underscores.");
        return;
      }
      if (password.length < 8 || password.length > 128) {
        setError("Password must be 8 to 128 characters.");
        return;
      }
    } else if (name === "" || password === "") {
      setError("Enter your username and password.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const me = signingUp
        ? await signUp({ username: name, password })
        : await logIn({ username: name, password });
      setUser(me);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className={styles.page}>
      <h1>Caffeine tracker</h1>
      <div className={styles.tabs} role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={!signingUp}
          className={signingUp ? "secondary" : undefined}
          onClick={() => switchMode("signin")}
        >
          Sign in
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={signingUp}
          className={signingUp ? undefined : "secondary"}
          onClick={() => switchMode("signup")}
        >
          Create account
        </button>
      </div>
      <form onSubmit={submit} noValidate>
        <label htmlFor="username">Username</label>
        <input
          id="username"
          name="username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
        />
        {signingUp && <p className="hint">3 to 30 letters, digits or underscores.</p>}
        <label htmlFor="password">Password</label>
        <input
          id="password"
          name="password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={signingUp ? "new-password" : "current-password"}
        />
        {signingUp && <p className="hint">8 to 128 characters. Spaces count.</p>}
        <ErrorMessage error={error} />
        <button type="submit" className={styles.submit} disabled={busy}>
          {signingUp ? "Create account" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
