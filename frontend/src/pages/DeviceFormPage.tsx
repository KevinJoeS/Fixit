import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Choices, Field, Select, TextArea, TextInput } from "@/components/ui/Field";
import { ErrorNotice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Category, Device, DeviceInput, SpecField } from "@/types/api";
import { today } from "@/utils/format";
import { CONDITION, WARRANTY } from "@/utils/labels";

const entries = <Key extends string>(labels: Record<Key, string>) =>
  (Object.keys(labels) as Key[]).map((value) => ({ value, label: labels[value] }));

function initial(category: Category, device?: Device) {
  return {
    category: category.slug,
    brand: device?.brand ?? "",
    model: device?.model ?? "",
    ageBy: device?.purchase_year == null && device?.approximate_age_years != null ? ("age" as const) : ("year" as const),
    purchase_year: String(device?.purchase_year ?? ""),
    approximate_age_years: String(device?.approximate_age_years ?? ""),
    weight_kg: String(device?.weight_kg ?? ""),
    condition: device?.condition ?? ("good" as Device["condition"]),
    warranty_status: device?.warranty_status ?? ("unknown" as Device["warranty_status"]),
    warranty_expires_on: device?.warranty_expires_on ?? "",
    usage_profile: device?.usage_profile ?? "",
    usage_notes: device?.usage_notes ?? "",
    specifications: Object.fromEntries((device?.specifications ?? []).map((item) => [item.key, item.value])),
  };
}

type Form = ReturnType<typeof initial>;

function toInput(form: Form): DeviceInput {
  const byYear = form.ageBy === "year";
  return {
    category: form.category,
    brand: form.brand,
    model: form.model,
    purchase_year: byYear ? Number(form.purchase_year) : null,
    approximate_age_years: byYear ? null : Number(form.approximate_age_years),
    weight_kg: form.weight_kg ? Number(form.weight_kg) : null,
    condition: form.condition,
    warranty_status: form.warranty_status,
    warranty_expires_on: form.warranty_status === "active" ? form.warranty_expires_on || null : null,
    usage_profile: form.usage_profile || null,
    usage_notes: form.usage_notes.trim() || null,
    specifications: Object.fromEntries(Object.entries(form.specifications).filter(([, value]) => value !== "")),
  };
}

function Specification({ field, value, onChange }: SpecificationProps) {
  return (
    <Field label={field.unit ? `${field.label} in ${field.unit}` : field.label} optional>
      {(control) =>
        field.type === "choice" ? (
          <Select {...control} value={value} onChange={(event) => onChange(event.target.value)}>
            <option value="">Not sure</option>
            {field.options?.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </Select>
        ) : (
          <TextInput
            {...control}
            value={value}
            type={field.type === "integer" ? "number" : "text"}
            min={field.min ?? undefined}
            max={field.max ?? undefined}
            maxLength={200}
            placeholder={field.placeholder ? `e.g. ${field.placeholder}` : undefined}
            onChange={(event) => onChange(event.target.value)}
          />
        )
      }
    </Field>
  );
}

interface SpecificationProps {
  field: SpecField;
  value: string;
  onChange: (value: string) => void;
}

function DeviceForm({ categories, device }: { categories: Category[]; device?: Device }) {
  const navigate = useNavigate();
  const start = categories.find((category) => category.slug === device?.category) ?? categories[0];
  const [form, setForm] = useState<Form | null>(start ? initial(start, device) : null);
  const save = useAction(async () => {
    if (!form) return;
    const saved = device ? await api.updateDevice(device.id, toInput(form)) : await api.createDevice(toInput(form));
    await navigate(`/app/devices/${saved.id}`);
  });
  if (!form) return null;
  const category = categories.find((item) => item.slug === form.category);
  const fields = save.error?.fields ?? {};
  const set = <Key extends keyof Form>(key: Key, value: Form[Key]) => setForm({ ...form, [key]: value });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void save.run();
      }}
    >
      <Section title="The device">
        <div className="grid max-w-2xl gap-5 sm:grid-cols-2">
          {categories.length > 1 && !device && (
            <Field label="Type of device" className="sm:col-span-2">
              {(control) => (
                <Select {...control} value={form.category} onChange={(event) => set("category", event.target.value)}>
                  {categories.map((item) => (
                    <option key={item.slug} value={item.slug}>
                      {item.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <Field label="Brand" error={fields.brand}>
            {(control) => (
              <TextInput
                {...control}
                required
                maxLength={80}
                placeholder="e.g. Lenovo"
                value={form.brand}
                onChange={(event) => set("brand", event.target.value)}
              />
            )}
          </Field>
          <Field label="Model" error={fields.model}>
            {(control) => (
              <TextInput
                {...control}
                required
                maxLength={120}
                placeholder="e.g. ThinkPad E14"
                value={form.model}
                onChange={(event) => set("model", event.target.value)}
              />
            )}
          </Field>
          <Choices
            legend="When did you get it?"
            value={form.ageBy}
            options={[
              { value: "year", label: "I know the year" },
              { value: "age", label: "Roughly" },
            ]}
            onChange={(value) => set("ageBy", value)}
          />
          {form.ageBy === "year" ? (
            <Field label="Purchase year" error={fields.purchase_year}>
              {(control) => (
                <TextInput
                  {...control}
                  type="number"
                  required
                  min={1990}
                  max={new Date().getFullYear()}
                  value={form.purchase_year}
                  onChange={(event) => set("purchase_year", event.target.value)}
                />
              )}
            </Field>
          ) : (
            <Field label="Age in years" error={fields.approximate_age_years}>
              {(control) => (
                <TextInput
                  {...control}
                  type="number"
                  required
                  min={0}
                  max={50}
                  step={0.5}
                  value={form.approximate_age_years}
                  onChange={(event) => set("approximate_age_years", event.target.value)}
                />
              )}
            </Field>
          )}
        </div>
      </Section>

      <Section title="Condition and warranty" intro="As it was before this problem.">
        <div className="max-w-2xl space-y-5">
          <Choices
            legend="General condition"
            value={form.condition}
            options={entries(CONDITION)}
            onChange={(value) => set("condition", value)}
          />
          <Choices
            legend="Warranty"
            value={form.warranty_status}
            options={entries(WARRANTY)}
            onChange={(value) => set("warranty_status", value)}
          />
          {form.warranty_status === "active" && (
            <Field label="Warranty ends on" optional error={fields.warranty_expires_on} className="max-w-60">
              {(control) => (
                <TextInput
                  {...control}
                  type="date"
                  min={today()}
                  value={form.warranty_expires_on}
                  onChange={(event) => set("warranty_expires_on", event.target.value)}
                />
              )}
            </Field>
          )}
        </div>
      </Section>

      <Section title="Specifications" intro="Leave out what you don't know. You can add it later.">
        <div className="grid max-w-2xl gap-5 sm:grid-cols-2">
          {category?.specifications.map((field) => (
            <Specification
              key={field.key}
              field={field}
              value={form.specifications[field.key] ?? ""}
              onChange={(value) => set("specifications", { ...form.specifications, [field.key]: value })}
            />
          ))}
          <Field
            label="Weight in kg"
            optional
            hint={category && `For the e-waste estimate. Otherwise FixIt assumes ${category.planning.weight_kg} kg.`}
            error={fields.weight_kg}
          >
            {(control) => (
              <TextInput
                {...control}
                type="number"
                min={0.01}
                max={500}
                step={0.01}
                value={form.weight_kg}
                onChange={(event) => set("weight_kg", event.target.value)}
              />
            )}
          </Field>
        </div>
      </Section>

      <Section title="What you use it for" intro="Helps to judge whether a repaired device would still suit you.">
        <div className="max-w-2xl space-y-5">
          <Field label="Main use" optional>
            {(control) => (
              <Select
                {...control}
                value={form.usage_profile}
                onChange={(event) => set("usage_profile", event.target.value)}
              >
                <option value="">Choose one</option>
                {category?.usage_profiles.map((profile) => (
                  <option key={profile.key} value={profile.key}>
                    {profile.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="What you need from it" optional error={fields.usage_notes}>
            {(control) => (
              <TextArea
                {...control}
                rows={3}
                maxLength={1000}
                placeholder="e.g. Has to run two screens and last a full lecture on battery"
                value={form.usage_notes}
                onChange={(event) => set("usage_notes", event.target.value)}
              />
            )}
          </Field>
          <ErrorNotice error={save.error} />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" pending={save.pending}>
              {device ? "Save changes" : "Add device"}
            </Button>
            <ButtonLink variant="secondary" to={device ? `/app/devices/${device.id}` : "/app/devices"}>
              Cancel
            </ButtonLink>
          </div>
        </div>
      </Section>
    </form>
  );
}

export default function DeviceFormPage() {
  const { deviceId } = useParams();
  const data = useResource(async () => {
    const [categories, device] = await Promise.all([
      api.categories(),
      deviceId ? api.device(deviceId) : Promise.resolve(undefined),
    ]);
    return { categories, device };
  }, deviceId ?? "new");
  return (
    <Page
      title={deviceId ? "Edit device" : "Add a device"}
      back={deviceId ? { to: `/app/devices/${deviceId}`, label: "Back to the device" } : { to: "/app/devices", label: "Devices" }}
    >
      <Load resource={data} what="the form">
        {({ categories, device }) => <DeviceForm key={device?.id ?? "new"} categories={categories} device={device} />}
      </Load>
    </Page>
  );
}
