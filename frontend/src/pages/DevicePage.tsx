import { useNavigate, useParams } from "react-router";
import { AlertActions } from "@/components/AlertActions";
import { ageText, isGone } from "@/components/DeviceRows";
import { Photo } from "@/components/Photo";
import { SessionRows } from "@/components/Rows";
import { criticalAlerts, openAlerts, SafetyAlert } from "@/components/SafetyAlert";
import { Button, ButtonLink } from "@/components/ui/Button";
import { ConfirmButton } from "@/components/ui/ConfirmButton";
import { ErrorNotice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { UsageLog } from "@/components/UsageLog";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Device, DeviceImage } from "@/types/api";
import { formatDate } from "@/utils/format";
import { CONDITION, WARRANTY } from "@/utils/labels";

function Details({ device }: { device: Device }) {
  const rows: [string, string | null | undefined][] = [
    ["Age", device.purchase_year ? `Bought in ${device.purchase_year}, ${ageText(device.age_years)}` : ageText(device.age_years)],
    ["Condition", CONDITION[device.condition]],
    [
      "Warranty",
      device.warranty_expires_on
        ? `${WARRANTY[device.warranty_status]}, until ${formatDate(device.warranty_expires_on)}`
        : WARRANTY[device.warranty_status],
    ],
    ...device.specifications.map((item): [string, string] => [
      item.label,
      item.unit ? `${item.value} ${item.unit}` : item.value,
    ]),
    ["Weight", device.weight_kg ? `${device.weight_kg} kg` : null],
    ["Main use", device.usage_profile_label],
    ["What you need from it", device.usage_notes],
  ];
  return (
    <dl className="grid max-w-2xl gap-x-6 gap-y-2 sm:grid-cols-[12rem_1fr]">
      {rows.map(([label, value]) =>
        value ? (
          <div key={label} className="contents">
            <dt className="text-muted">{label}</dt>
            <dd className="mb-2 font-semibold break-words sm:mb-0">{value}</dd>
          </div>
        ) : null,
      )}
    </dl>
  );
}

function Photos({ images, onChange }: { images: DeviceImage[]; onChange: () => void }) {
  const remove = useAction(async (id: string) => {
    await api.deleteImage(id);
    onChange();
  });
  if (!images.length) return <p className="text-muted">No photos yet. You can add them when you start a check.</p>;
  return (
    <>
      <ul className="grid grid-cols-2 gap-5 sm:grid-cols-3 lg:grid-cols-4">
        {images.map((image) => (
          <li key={image.id} className="space-y-1">
            <Photo image={{ id: image.id, view_label: image.view_label }} className="border border-line" />
            <p className="font-semibold">{image.view_label}</p>
            <p className="text-sm text-muted">{formatDate(image.created_at)}</p>
            <Button
              variant="quiet"
              disabled={remove.pending}
              onClick={() => {
                if (window.confirm(`Delete this photo (${image.view_label})? This cannot be undone.`)) {
                  void remove.run(image.id);
                }
              }}
            >
              Delete<span className="sr-only"> photo: {image.view_label}</span>
            </Button>
          </li>
        ))}
      </ul>
      <ErrorNotice error={remove.error} />
    </>
  );
}

export default function DevicePage() {
  const { deviceId = "" } = useParams();
  const navigate = useNavigate();
  const data = useResource(async () => {
    const [device, sessions, images] = await Promise.all([
      api.device(deviceId),
      api.sessions(deviceId),
      api.deviceImages(deviceId),
    ]);
    return { device, sessions, images };
  }, deviceId);
  const remove = useAction(async () => {
    await api.deleteDevice(deviceId);
    await navigate("/app/devices");
  });
  const device = data.data?.device;
  const alerts = openAlerts(device?.open_alerts ?? []);
  const blocked = criticalAlerts(alerts).length > 0;

  return (
    <Page
      title={device?.name ?? "Device"}
      intro={device && device.category_name}
      back={{ to: "/app/devices", label: "Devices" }}
      actions={
        device && (
          <>
            <ButtonLink to={`/app/devices/${deviceId}/edit`} variant="secondary">
              Edit
            </ButtonLink>
            {!blocked && !isGone(device.usage_history.at(-1)?.event) && (
              <ButtonLink to={`/app/devices/${deviceId}/diagnose`}>Start a check</ButtonLink>
            )}
          </>
        )
      }
    >
      <Load resource={data} what="the device">
        {({ device, sessions, images }) => (
          <>
            {alerts.length > 0 && (
              <div className="space-y-4 pb-8">
                {alerts.map((alert) => (
                  <SafetyAlert key={alert.id} alert={alert}>
                    <AlertActions alert={alert} onResolved={data.reload} />
                  </SafetyAlert>
                ))}
              </div>
            )}
            <Section title="Checks">
              {sessions.length ? (
                <SessionRows sessions={sessions} showDevice={false} />
              ) : (
                <p className="text-muted">No checks yet.</p>
              )}
            </Section>
            <Section title="Details">
              <Details device={device} />
            </Section>
            <Section title="Photos">
              <Photos images={images} onChange={data.reload} />
            </Section>
            <Section
              title="What happened next"
              intro="E-waste counts as avoided once you confirm that the device was repaired and is still in use."
            >
              <UsageLog device={device} onChange={(changed) => data.set({ device: changed, sessions, images })} />
            </Section>
            <Section title="Delete">
              <ConfirmButton
                label="Delete this device"
                question={`Delete ${device.name}, with its checks, photos and reports? This cannot be undone.`}
                confirmLabel="Delete everything"
                pending={remove.pending}
                onConfirm={() => remove.run()}
              />
              <ErrorNotice error={remove.error} />
            </Section>
          </>
        )}
      </Load>
    </Page>
  );
}
