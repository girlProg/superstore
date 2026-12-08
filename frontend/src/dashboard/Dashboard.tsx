import { useEffect } from "react";

import type { Session, Store } from "../api/types";
import { useRead } from "../api/useRead";
import { Band, StoreMark } from "../components/Band";
import { Link } from "../components/Link";
import { Notice } from "../components/Notice";
import { GroupsSection } from "./GroupsSection";
import { CategoriesSection } from "./CategoriesSection";
import { BannersSection } from "./BannersSection";
import { ProductPhotosSection } from "./ProductPhotosSection";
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

function DashboardSection({ store, section, onSaved, token }: Props & { token: string }) {
  switch (section) {
    case "store":
      return <StoreSettingsForm store={store} token={token} onSaved={onSaved} />;
    case "categories":
      return <CategoriesSection token={token} />;
    case "groups":
      return <GroupsSection token={token} />;
    case "banners":
      return <BannersSection token={token} />;
    case "photos":
      return <ProductPhotosSection token={token} />;
    default:
      return (
        <>
          <h1>Dashboard</h1>
          <p className="notice">Choose what to change from the menu.</p>
        </>
      );
  }
}

export function Dashboard({ store, section, onSaved }: Props) {
  const session = useRead<Session>("/api/v1/session/");
  if (session.state !== "ready") {
    return <Notice answers={[session]} />;
  }
  if (!session.data.is_staff) {
    return <SendToSignIn />;
  }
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
        <Link to="/dashboard/store" aria-current={section === "store" ? "page" : undefined}>
          Store settings
        </Link>
        <Link
          to="/dashboard/categories"
          aria-current={section === "categories" ? "page" : undefined}
        >
          Categories
        </Link>
        <Link to="/dashboard/groups" aria-current={section === "groups" ? "page" : undefined}>
          Groups
        </Link>
        <Link to="/dashboard/banners" aria-current={section === "banners" ? "page" : undefined}>
          Banners
        </Link>
        <Link to="/dashboard/photos" aria-current={section === "photos" ? "page" : undefined}>
          Product photos
        </Link>
        <Link to="/">View shop</Link>
      </nav>
      <main className="dashboard">
        <DashboardSection
          store={store}
          section={section}
          onSaved={onSaved}
          token={session.data.csrf_token}
        />
      </main>
    </>
  );
}
