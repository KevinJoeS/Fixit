import { ArrowLeft, LoaderCircle } from "lucide-react";
import { type ReactNode, useEffect } from "react";
import { Link } from "react-router";
import type { Resource } from "@/hooks/useResource";
import { ErrorNotice } from "./Notice";

export function useTitle(title: string) {
  useEffect(() => {
    document.title = title ? `${title} | FixIt` : "FixIt";
  }, [title]);
}

interface PageProps {
  title: string;
  /** Only when the browser tab needs different words from the heading. */
  tabTitle?: string;
  intro?: ReactNode;
  back?: { to: string; label: string };
  actions?: ReactNode;
  /** Fills the right side of the dark band on wide screens. */
  picture?: ReactNode;
  /** Closes the dark band, below the title. */
  figures?: ReactNode;
  children: ReactNode;
}

export function Page({ title, tabTitle, intro, back, actions, picture, figures, children }: PageProps) {
  useTitle(tabTitle ?? title);
  return (
    <>
      <header className="page-band on-dark mb-8 pt-6 pb-8 text-white sm:pt-8 sm:pb-10">
        <div className={picture ? "grid items-center gap-x-10 md:grid-cols-[minmax(0,1fr)_auto]" : ""}>
          <div className={picture ? "space-y-7" : "flex flex-wrap items-end justify-between gap-x-8 gap-y-5"}>
            <div className="max-w-2xl min-w-0">
              {back && (
                <Link
                  to={back.to}
                  className="mb-3 inline-flex items-center gap-1.5 py-1 text-sm text-accent-soft underline underline-offset-4 hover:text-white"
                >
                  <ArrowLeft aria-hidden className="size-4" />
                  {back.label}
                </Link>
              )}
              <h1 className="text-3xl font-extrabold tracking-tight break-words sm:text-[2.6rem]">{title}</h1>
              {intro && <div className="mt-2 text-lg text-accent-soft">{intro}</div>}
            </div>
            {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
          </div>
          {picture && <div className="hidden md:block">{picture}</div>}
        </div>
        {figures && <div className="mt-8">{figures}</div>}
      </header>
      {children}
    </>
  );
}

interface SectionProps {
  title: string;
  intro?: ReactNode;
  children: ReactNode;
  id?: string;
}

/** The layout of a service manual: the heading beside the content, each section on its own sheet. */
export function Section({ title, intro, children, id }: SectionProps) {
  return (
    <section
      aria-labelledby={id ? `${id}-title` : undefined}
      id={id}
      className="panel mb-5 grid gap-x-10 gap-y-4 p-5 sm:p-7 lg:grid-cols-[13rem_minmax(0,1fr)]"
    >
      <div>
        <h2 id={id ? `${id}-title` : undefined} className="text-xl font-bold">
          {title}
        </h2>
        {intro && <div className="mt-1.5 text-sm text-muted">{intro}</div>}
      </div>
      <div className="section-body min-w-0">{children}</div>
    </section>
  );
}

export function Loading({ children = "Loading" }: { children?: ReactNode }) {
  return (
    <p role="status" className="flex items-center gap-3 py-8 text-muted">
      <LoaderCircle aria-hidden className="size-5 animate-spin text-accent" />
      {children}
    </p>
  );
}

/** Shows the loading and error states of a resource, and the content once there is some. */
export function Load<T>({
  resource,
  what,
  children,
}: {
  resource: Resource<T>;
  what: string;
  children: (data: T) => ReactNode;
}) {
  if (resource.data !== undefined) {
    return (
      <>
        {resource.error && (
          <div className="pb-6">
            <ErrorNotice error={resource.error} retry={resource.reload} />
          </div>
        )}
        {children(resource.data)}
      </>
    );
  }
  if (resource.error) {
    // Asking again does not bring back what is not there.
    return <ErrorNotice error={resource.error} retry={resource.error.status === 404 ? undefined : resource.reload} />;
  }
  return <Loading>Loading {what}</Loading>;
}
