import { useEffect } from "react";

import type { Session, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { Band, StoreMark } from "../components/Band";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { StoreSettingsForm } from "./StoreSettingsForm";

function SendToSignIn() {
  useEffect(() => {
    // The backend's page, not a screen of the shop, so the browser must load it.
    window.location.replace("/api/v1/sign-in/");
  }, []);
  return <p className="notice">Opening sign in…</p>;
}

interface Props {
  store: Store;
  section: string;
  onSaved: (store: Store) => void;
}

export function Dashboard({ store, section, onSaved }: Props) {
  const session = useRead<Session>("/api/v1/session/");
  if (session.state !== "ready") {
    return <Notice answers={[session]} />;
  }
  if (!session.data.is_staff) {
    return <SendToSignIn />;
  }
  const onStore = section === "store";
  return (
    <>
      <Band store={store} className="band-dashboard">
        <div className="store">
          <StoreMark store={store} />
          <div className="store-words">
            <p className="store-name">{store.name}</p>
            <p>Staff dashboard</p>
          </div>
        </div>
      </Band>
      <nav className="chips" aria-label="Dashboard menu">
        <Link to="/dashboard/store" aria-current={onStore ? "page" : undefined}>
          Store settings
        </Link>
        <Link to="/">View shop</Link>
      </nav>
      <main className="dashboard">
        {onStore ? (
          <StoreSettingsForm store={store} token={session.data.csrf_token} onSaved={onSaved} />
        ) : (
          <>
            <h1>Dashboard</h1>
            <p className="notice">Choose what to change from the menu.</p>
          </>
        )}
      </main>
    </>
  );
}
