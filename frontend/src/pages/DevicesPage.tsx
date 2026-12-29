import { Plus } from "lucide-react";
import { DeviceRows } from "@/components/DeviceRows";
import { ButtonLink } from "@/components/ui/Button";
import { Load, Page } from "@/components/ui/Page";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";

export default function DevicesPage() {
  const list = useResource(async () => {
    const [devices, impact] = await Promise.all([api.devices(), api.impact()]);
    return { devices, states: Object.fromEntries(impact.devices.map((item) => [item.device_id, item.state])) };
  }, "devices");
  return (
    <Page
      title="Devices"
      actions={
        <ButtonLink to="/app/devices/new">
          <Plus aria-hidden className="size-4" />
          Add a device
        </ButtonLink>
      }
    >
      <Load resource={list} what="your devices">
        {({ devices, states }) =>
          devices.length ? (
            <DeviceRows devices={devices} states={states} />
          ) : (
            <p className="text-lg text-muted">No devices yet. Add the one you have a problem with.</p>
          )
        }
      </Load>
    </Page>
  );
}
