import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { PhotoFindings } from "@/components/PhotoFindings";
import { type PendingPhoto, PhotoPicker } from "@/components/PhotoPicker";
import { Button } from "@/components/ui/Button";
import { ErrorNotice, Notice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Capabilities, Category, DeviceImage, Session } from "@/types/api";

interface PhotosProps {
  session: Session;
  category?: Category;
  capabilities: Capabilities;
  onSession: (session: Session) => void;
}

function Photos({ session, category, capabilities, onSession }: PhotosProps) {
  const navigate = useNavigate();
  const [images, setImages] = useState(session.images);
  const [current, setCurrent] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingPhoto[]>([]);
  const started = useRef(false);

  const replace = (image: DeviceImage) =>
    setImages((all) => all.map((item) => (item.id === image.id ? image : item)));
  // A photo can raise a safety alert, so the check itself is read again after every change.
  const refresh = async () => onSession(await api.session(session.id));

  const analyse = useAction(async (waiting: DeviceImage[]) => {
    try {
      for (const image of waiting) {
        setCurrent(image.id);
        replace(await api.analyseImage(image.id));
      }
    } finally {
      setCurrent(null);
    }
    await refresh();
  });
  const upload = useAction(async () => {
    const stored = await api.uploadImages(session.device.id, pending, session.id);
    for (const photo of pending) URL.revokeObjectURL(photo.url);
    setPending([]);
    setImages((all) => [...all, ...stored]);
    void analyse.run(stored);
  });
  const remove = useAction(async (image: DeviceImage) => {
    await api.deleteImage(image.id);
    setImages((all) => all.filter((item) => item.id !== image.id));
    await refresh();
  });

  const { run } = analyse;
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const waiting = session.images.filter((image) => !image.analysis);
    if (waiting.length) void run(waiting);
  }, [session.images, run]);

  const busy = analyse.pending || upload.pending;
  const done = session.status === "completed";

  return (
    <>
      <div aria-live="polite" className="sr-only">
        {busy ? "Checking photos" : images.length ? "All photos are checked" : ""}
      </div>
      {images.map((image) => (
        <PhotoFindings
          key={image.id}
          image={image}
          analysing={current === image.id || (analyse.pending && !image.analysis)}
          onChange={(changed) => {
            replace(changed);
            void refresh();
          }}
          onAnalyse={busy ? undefined : () => analyse.run([image])}
          onDelete={
            busy || remove.pending
              ? undefined
              : () => {
                  if (window.confirm("Delete this photo? This cannot be undone.")) void remove.run(image);
                }
          }
        />
      ))}
      <ErrorNotice error={analyse.error ?? remove.error} />
      {images.length > 0 && (
        <div className="border-t border-line py-6">
          <Button disabled={busy} onClick={() => navigate(`/app/sessions/${session.id}`)} className="px-6 text-lg">
            {busy ? "Checking photos" : done ? "Back to the results" : "Continue to the questions"}
          </Button>
        </div>
      )}
      {category && (
        <Section
          title={images.length ? "Add more photos" : "Add photos"}
          intro="Photos join this check, and the evidence is weighed again."
        >
          {!capabilities.vision.available && (
            <Notice className="mb-5">This server has no image model. Photos are stored for your report, but not checked.</Notice>
          )}
          <PhotoPicker
            views={category.image_views}
            limits={capabilities.photos}
            photos={pending}
            onChange={setPending}
            disabled={busy}
          />
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button disabled={!pending.length || analyse.pending} pending={upload.pending} onClick={() => upload.run()}>
              Upload
            </Button>
            {images.length === 0 && (
              <Button variant="secondary" onClick={() => navigate(`/app/sessions/${session.id}`)}>
                Go back without photos
              </Button>
            )}
          </div>
          <div className="mt-4">
            <ErrorNotice error={upload.error} />
          </div>
        </Section>
      )}
    </>
  );
}

export default function SessionImagesPage() {
  const { sessionId = "" } = useParams();
  const data = useResource(async () => {
    const [session, categories, capabilities] = await Promise.all([
      api.session(sessionId),
      api.categories(),
      api.capabilities(),
    ]);
    return { session, category: categories.find((item) => item.slug === session.device.category), capabilities };
  }, sessionId);
  // Safety first: a dangerous finding leaves this page at once.
  if (data.data?.session.status === "safety_stopped") return <Navigate to={`/app/sessions/${sessionId}`} replace />;
  return (
    <Page
      title="Photos"
      intro="What can be seen from the outside. A photo never proves a fault inside the device, so please confirm each finding."
      back={{ to: `/app/sessions/${sessionId}`, label: "Back to the check" }}
    >
      <Load resource={data} what="the photos">
        {(loaded) => (
          <Photos
            session={loaded.session}
            category={loaded.category}
            capabilities={loaded.capabilities}
            onSession={(session) => data.set({ ...loaded, session })}
          />
        )}
      </Load>
    </Page>
  );
}
