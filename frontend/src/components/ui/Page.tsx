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
  children: ReactNode;
}

export function Page({ title, tabTitle, intro, back, actions, children }: PageProps) {
  useTitle(tabTitle ?? title);
  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4 pb-8">
        <div className="max-w-2xl min-w-0">
          {back && (
            <Link to={back.to} className="link mb-3 inline-flex items-center gap-1.5 py-1 text-sm">
              <ArrowLeft aria-hidden className="size-4" />
              {back.label}
            </Link>
          )}
          <h1 className="text-3xl font-bold break-words sm:text-4xl">{title}</h1>
          {intro && <div className="mt-2 text-lg text-muted">{intro}</div>}
        </div>
        {actions && <div className="flex flex-wrap gap-3">{actions}</div>}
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

/** The layout of a service manual: the heading beside the content, and a rule between sections. */
export function Section({ title, intro, children, id }: SectionProps) {
  return (
    <section
      aria-labelledby={id ? `${id}-title` : undefined}
      id={id}
      className="grid gap-x-10 gap-y-4 border-t border-line py-8 lg:grid-cols-[15rem_minmax(0,1fr)]"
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
