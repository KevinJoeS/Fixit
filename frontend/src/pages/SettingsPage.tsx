import { type FormEvent, useState } from "react";
import { CurrencySelect } from "@/components/CurrencySelect";
import { Button } from "@/components/ui/Button";
import { Field, TextInput } from "@/components/ui/Field";
import { ErrorNotice, Notice } from "@/components/ui/Notice";
import { Load, Page, Section } from "@/components/ui/Page";
import { useProfile } from "@/contexts/ProfileContext";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";

const submit = (run: () => unknown) => (event: FormEvent) => {
  event.preventDefault();
  run();
};

function ProfileForm() {
  const { profile, setProfile } = useProfile();
  const [name, setName] = useState(profile.name);
  const [currency, setCurrency] = useState(profile.currency);
  const [saved, setSaved] = useState(false);
  const save = useAction(async () => {
    const updated = await api.updateProfile(name, currency);
    setProfile(updated);
    setName(updated.name); // The server trims it.
    setSaved(true);
  });
  const changed = name !== profile.name || currency !== profile.currency;
  return (
    <form className="max-w-md space-y-5" onSubmit={submit(save.run)}>
      <Field label="Name" optional hint="Appears on your reports." error={save.error?.fields.name}>
        {(control) => (
          <TextInput
            {...control}
            maxLength={120}
            autoComplete="name"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        )}
      </Field>
      <Field
        label="Currency"
        hint="For new assessments. Amounts you saved earlier are not converted."
        error={save.error?.fields.currency}
      >
        {(control) => (
          <CurrencySelect {...control} value={currency} onChange={(event) => setCurrency(event.target.value)} />
        )}
      </Field>
      <ErrorNotice error={save.error} />
      {saved && !changed && <Notice tone="success">Saved.</Notice>}
      <Button type="submit" pending={save.pending} disabled={!changed}>
        Save
      </Button>
    </form>
  );
}

function ServerFeatures() {
  const capabilities = useResource(api.capabilities, "capabilities");
  return (
    <Load resource={capabilities} what="the features">
      {({ vision, language_model: model }) => (
        <dl className="max-w-3xl space-y-6">
          <div>
            <dt className="font-semibold">Descriptions: {model.available ? model.provider : "FixIt's rules only"}</dt>
            <dd className="text-muted">
              {model.available
                ? `${model.model} can suggest which problem you mean. ${model.online ? "It works over the internet, and FixIt asks you before each check." : "It runs on this computer."}`
                : "Your descriptions stay on this computer."}
            </dd>
          </div>
          <div>
            <dt className="font-semibold">Photo analysis: {vision.available ? "on" : "off"}</dt>
            <dd className="text-muted">
              {vision.available
                ? `${vision.model} looks for damage that can be seen from outside.`
                : "Photos are stored and added to reports, but nothing is detected in them."}
            </dd>
          </div>
        </dl>
      )}
    </Load>
  );
}

export default function SettingsPage() {
  return (
    <Page title="Settings">
      <Section title="Profile">
        <ProfileForm />
      </Section>
      <Section title="AI help">
        <ServerFeatures />
      </Section>
    </Page>
  );
}
