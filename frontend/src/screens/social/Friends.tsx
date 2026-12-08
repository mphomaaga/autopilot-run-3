import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  acceptFriendRequest,
  deleteFriendship,
  listFriends,
  sendFriendRequest,
} from "../../api/endpoints";
import type { FriendsPage } from "../../api/types";
import ErrorMessage from "../../components/ErrorMessage";
import { formatStars } from "../../lib/format";
import styles from "./Social.module.css";

export default function Friends() {
  const [page, setPage] = useState<FriendsPage | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [username, setUsername] = useState("");
  const [busy, setBusy] = useState(false);
  /** The friendship id waiting for "remove" to be confirmed. */
  const [confirmingId, setConfirmingId] = useState<number | null>(null);

  const reload = useCallback(async () => {
    try {
      setPage(await listFriends());
    } catch (err) {
      setError(err);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  /** Runs one action, shows the server's message if it fails, and fetches the lists again either way. */
  async function act(action: () => Promise<unknown>, done?: string): Promise<boolean> {
    setBusy(true);
    setError(null);
    setNotice(null);
    let ok = true;
    try {
      await action();
      if (done) setNotice(done);
    } catch (err) {
      ok = false;
      setError(err);
    }
    await reload();
    setBusy(false);
    return ok;
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const name = username.trim();
    if (name === "") {
      setNotice(null);
      setError("Enter a username.");
      return;
    }
    const ok = await act(() => sendFriendRequest(name), `Request sent to ${name}.`);
    if (ok) setUsername("");
  }

  return (
    <section>
      <h1>Friends</h1>
      <p className={styles.note}>Once a request is accepted, both people see each other's top 5.</p>

      <form onSubmit={send} className={styles.form} noValidate>
        <label htmlFor="friend-username">Add a friend by username</label>
        <input
          id="friend-username"
          name="username"
          type="text"
          autoComplete="off"
          autoCapitalize="none"
          maxLength={128}
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
        <button type="submit" disabled={busy}>
          Send request
        </button>
      </form>

      <ErrorMessage error={error} />
      {notice && (
        <p className={styles.ok} role="status">
          {notice}
        </p>
      )}
      {!page && !error && <p role="status">Loading...</p>}

      {page && (
        <>
          <h2 className={styles.heading}>Requests for you</h2>
          {page.incoming.length === 0 ? (
            <p className={styles.empty}>No requests waiting.</p>
          ) : (
            <ul className={styles.list}>
              {page.incoming.map((req) => (
                <li key={req.id} className={styles.row}>
                  <span className={styles.rowName}>{req.username}</span>
                  <span className={styles.actions}>
                    <button
                      type="button"
                      disabled={busy}
                      aria-label={`Accept request from ${req.username}`}
                      onClick={() => void act(() => acceptFriendRequest(req.id))}
                    >
                      Accept
                    </button>
                    <button
                      type="button"
                      className="secondary"
                      disabled={busy}
                      aria-label={`Decline request from ${req.username}`}
                      onClick={() => void act(() => deleteFriendship(req.id))}
                    >
                      Decline
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          )}

          <h2 className={styles.heading}>Requests you sent</h2>
          {page.outgoing.length === 0 ? (
            <p className={styles.empty}>No requests sent.</p>
          ) : (
            <ul className={styles.list}>
              {page.outgoing.map((req) => (
                <li key={req.id} className={styles.row}>
                  <span className={styles.rowName}>{req.username}</span>
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy}
                    aria-label={`Cancel request to ${req.username}`}
                    onClick={() => void act(() => deleteFriendship(req.id))}
                  >
                    Cancel
                  </button>
                </li>
              ))}
            </ul>
          )}

          <h2 className={styles.heading}>Your friends</h2>
          {page.friends.length === 0 && <p className={styles.empty}>No friends yet.</p>}
          {page.friends.map((friend) => (
            <div key={friend.id} className={styles.card}>
              <div className={styles.cardHead}>
                <h3 className={styles.cardName}>{friend.username}</h3>
                {confirmingId !== friend.id && (
                  <button
                    type="button"
                    className="secondary"
                    disabled={busy}
                    aria-label={`Remove ${friend.username}`}
                    onClick={() => setConfirmingId(friend.id)}
                  >
                    Remove
                  </button>
                )}
              </div>
              {confirmingId === friend.id && (
                <div className={styles.confirm} role="group" aria-label={`Remove ${friend.username}?`}>
                  <p>Remove {friend.username} from your friends? You will stop seeing each other's top 5.</p>
                  <div className={styles.actions}>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={async () => {
                        await act(() => deleteFriendship(friend.id));
                        setConfirmingId(null);
                      }}
                    >
                      Yes, remove
                    </button>
                    <button type="button" className="secondary" onClick={() => setConfirmingId(null)}>
                      Keep
                    </button>
                  </div>
                </div>
              )}
              {friend.top.length === 0 ? (
                <p className={styles.empty}>No top 5 yet. A drink needs at least 3 ratings.</p>
              ) : (
                <ol className={styles.top} aria-label={`${friend.username}'s top 5`}>
                  {friend.top.slice(0, 5).map((drink, i) => (
                    <li key={`${drink.drink_name}-${i}`}>
                      <span>
                        {i + 1}. {drink.drink_name}
                      </span>
                      <span className={styles.stars}>{formatStars(drink.average_stars)} ★</span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          ))}
        </>
      )}
    </section>
  );
}
