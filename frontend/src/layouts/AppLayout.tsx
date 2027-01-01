import { useEffect, useRef } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigation } from "react-router";
import { Wordmark } from "@/components/Wordmark";
import { ProfileProvider } from "@/contexts/ProfileContext";

const LINKS = [
  { to: "/app", label: "Overview", end: true },
  { to: "/app/devices", label: "Devices" },
  { to: "/app/reports", label: "Reports" },
  { to: "/app/settings", label: "Settings" },
];

/** The frame around every page of the app. */
export function AppLayout() {
  const location = useLocation();
  const moving = useNavigation().state !== "idle";
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);
  const demoMode = import.meta.env.VITE_DEMO_MODE === "true";

  useEffect(() => {
    // After a page change the keyboard starts at the new content, not at the link that was used.
    if (first.current) first.current = false;
    else main.current?.focus({ preventScroll: true });
  }, [location.pathname]);

  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="absolute left-4 z-10 -translate-y-20 rounded-control bg-ink px-4 py-2 text-white focus:translate-y-3"
      >
        Skip to the content
      </a>
      {/* Shown while the next page is still loading, after a short wait so that quick changes do not flicker */}
      {moving && <div role="progressbar" aria-label="Loading the page" className="page-progress" />}
      <header className="on-dark border-b border-white/15 bg-accent-deep text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 px-4 sm:px-6">
          <Link to="/app" className="py-3" aria-label="FixIt overview">
            <Wordmark dark />
          </Link>
          <nav aria-label="Main" className="w-full sm:w-auto">
            <ul className="-mx-2 flex">
              {LINKS.map((link) => (
                <li key={link.to}>
                  <NavLink
                    to={link.to}
                    end={link.end}
                    className={({ isActive }) =>
                      `flex min-h-11 items-center border-b-[3px] px-2 pt-[3px] sm:min-h-15 sm:px-3 ${
                        isActive ? "border-white font-bold" : "border-transparent text-accent-soft hover:text-white"
                      }`
                    }
                  >
                    {link.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      {demoMode && (
        <aside className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-sm text-amber-950">
          Hackathon Demo Mode: Data is temporary and may reset when the backend restarts. Please don't enter personal
          information.
        </aside>
      )}
      <main ref={main} id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-4 pb-10 outline-none sm:px-6 sm:pb-14">
        <ProfileProvider>
          <Outlet />
        </ProfileProvider>
      </main>
      <footer className="border-t border-line bg-surface">
        <p className="mx-auto max-w-6xl px-4 py-5 text-sm text-muted sm:px-6">
          FixIt gives an AI-assisted preliminary assessment. It is not a certified technician's diagnosis.{" "}
          <Link to="/about" className="link">
            How FixIt works
          </Link>
        </p>
      </footer>
    </div>
  );
}
