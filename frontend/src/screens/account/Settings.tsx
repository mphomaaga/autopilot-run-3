import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { logOut, setBedtime } from "../../api/endpoints";
import { useAuth } from "../../auth/AuthContext";
import ErrorMessage from "../../components/ErrorMessage";
import styles from "./Account.module.css";

export default function Settings() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const [bedtime, setBedtimeValue] = useState(user?.bedtime ?? "23:00");
  const [error, setError] = useState<unknown>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user) setBedtimeValue(user.bedtime);
  }, [user]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    if (!/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(bedtime)) {
      setError("Choose a bedtime from 00:00 to 23:59.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      setUser(await setBedtime(bedtime));
      setSaved(true);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    try {
      await logOut();
    } catch (err) {
      setError(err);
      setBusy(false);
      return;
    }
    setUser(null);
    navigate("/signin", { replace: true });
  }

  return (
    <section>
      <h1>Settings</h1>
      <p>
        Signed in as <strong>{user?.username}</strong>.
      </p>
      <form onSubmit={save} noValidate>
        <label htmlFor="bedtime">Bedtime</label>
        <input
          id="bedtime"
          name="bedtime"
          type="time"
          value={bedtime}
          onChange={(e) => {
            setBedtimeValue(e.target.value);
            setSaved(false);
          }}
        />
        <p className="hint">Times are shown in South African time (Africa/Johannesburg).</p>
        <ErrorMessage error={error} />
        {saved && (
          <p className={styles.saved} role="status">
            Bedtime saved.
          </p>
        )}
        <button type="submit" className={styles.submit} disabled={busy}>
          Save bedtime
        </button>
      </form>
      <hr className={styles.rule} />
      <button type="button" className="secondary" onClick={signOut} disabled={busy}>
        Sign out
      </button>
    </section>
  );
}
