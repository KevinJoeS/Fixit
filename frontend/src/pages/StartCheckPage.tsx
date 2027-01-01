import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { type PendingPhoto, PhotoPicker } from "@/components/PhotoPicker";
import { criticalAlerts, SafetyAlert } from "@/components/SafetyAlert";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Field, TextArea } from "@/components/ui/Field";
import { ErrorNotice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Capabilities, Category, Device } from "@/types/api";

interface StartFormProps {
  device: Device;
  category: Category;
  capabilities: Capabilities;
}

function StartForm({ device, category, capabilities }: StartFormProps) {
  const navigate = useNavigate();
  const [description, setDescription] = useState("");
  const [photos, setPhotos] = useState<PendingPhoto[]>([]);
  const [allowOnline, setAllowOnline] = useState(false);
  const { language_model: model } = capabilities;
  const start = useAction(async () => {
    let ready = photos;
    const waiting = photos.filter((photo) => !photo.uploadedId);
    if (waiting.length) {
      const stored = await api.uploadImages(device.id, waiting);
      // Remembered, so a second attempt after an error does not send the same photos again.
      const ids = new Map(waiting.map((photo, index) => [photo.id, stored[index]?.id]));
      ready = photos.map((photo) => ({ ...photo, uploadedId: photo.uploadedId ?? ids.get(photo.id) }));
      setPhotos(ready);
    }
    const images = ready.flatMap((photo) => photo.uploadedId ?? []);
    const session = await api.startSession(device.id, description, images, allowOnline);
    const toPhotos = images.length > 0 && session.status !== "safety_stopped";
    await navigate(toPhotos ? `/app/sessions/${session.id}/images` : `/app/sessions/${session.id}`, { replace: true });
  });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void start.run();
      }}
    >
      <Section title="The problem">
        <Field
          label="What is wrong, and since when?"
          hint="Use your own words. Say what you see, hear or smell, and what happened before it began."
          error={start.error?.fields.description}
          className="max-w-2xl"
        >
          {(control) => (
            <TextArea
              {...control}
              rows={5}
              required
              minLength={5}
              maxLength={2000}
              placeholder="e.g. Since Monday it shuts down after about ten minutes, and the fan is very loud."
              value={description}
              onChange={(event) => setDescription(event.target.value)}
            />
          )}
        </Field>
        {model.available && model.online && (
          <div className="mt-6 max-w-2xl rounded-control border border-line p-4">
            <label className="flex min-h-11 items-center gap-3 font-semibold">
              <input
                type="checkbox"
                className="size-5 shrink-0"
                aria-describedby="online-note"
                checked={allowOnline}
                onChange={(event) => setAllowOnline(event.target.checked)}
              />
              Let {model.provider} help to recognise the problem
            </label>
            <div id="online-note" className="mt-1 space-y-2 text-sm text-muted">
              <p>
                Useful if you are not sure how to describe it. Only the text above is sent over the internet, not your
                photos or answers. You confirm the suggestion, and FixIt's own rules do the rest.
              </p>
              <p>
                Google may use the text to improve its products, and people may read it. Leave out names, addresses and
                passwords. Tick this only if you are 18 or older.
              </p>
            </div>
          </div>
        )}
      </Section>
      <Section
        title="Photos (optional)"
        intro={
          <>
            <p>Helpful when you can see damage. A photo cannot show faults inside the device.</p>
            {!capabilities.vision.available && (
              <p className="mt-2 font-semibold text-ink">
                This server has no image model. Photos are stored for your report, but not checked.
              </p>
            )}
          </>
        }
      >
        <PhotoPicker
          views={category.image_views}
          limits={capabilities.photos}
          photos={photos}
          onChange={setPhotos}
          disabled={start.pending}
        />
        <div className="mt-6 space-y-4">
          <ErrorNotice error={start.error} />
          <Button type="submit" pending={start.pending} className="px-6 text-lg">
            {start.pending && photos.length ? "Uploading photos" : "Start the check"}
          </Button>
        </div>
      </Section>
    </form>
  );
}

export default function StartCheckPage() {
  const { deviceId = "" } = useParams();
  const data = useResource(async () => {
    const [device, categories, capabilities] = await Promise.all([
      api.device(deviceId),
      api.categories(),
      api.capabilities(),
    ]);
    return { device, category: categories.find((item) => item.slug === device.category), capabilities };
  }, deviceId);
  return (
    <Page
      title="Start a check"
      intro={data.data?.device.name}
      back={{ to: `/app/devices/${deviceId}`, label: "Back to the device" }}
    >
      <Load resource={data} what="the form">
        {({ device, category, capabilities }) => {
          const blocking = criticalAlerts(device.open_alerts);
          if (blocking.length) {
            return blocking.map((alert) => (
              <SafetyAlert key={alert.id} alert={alert}>
                <ButtonLink to={`/app/devices/${device.id}`} variant="secondary">
                  Go to the device
                </ButtonLink>
              </SafetyAlert>
            ));
          }
          if (!category) return <p>FixIt does not support this type of device any more.</p>;
          return <StartForm device={device} category={category} capabilities={capabilities} />;
        }}
      </Load>
    </Page>
  );
}
