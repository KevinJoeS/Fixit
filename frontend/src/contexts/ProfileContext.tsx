import { createContext, type ReactNode, useContext } from "react";
import { Load } from "@/components/ui/Page";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import type { Profile } from "@/types/api";

interface ProfileState {
  profile: Profile;
  setProfile: (profile: Profile) => void;
}

const ProfileContext = createContext<ProfileState | null>(null);

/** Loads the local profile first, so every page below knows the currency. */
export function ProfileProvider({ children }: { children: ReactNode }) {
  const resource = useResource(api.profile, "profile");
  return (
    <Load resource={resource} what="FixIt">
      {(profile) => <ProfileContext value={{ profile, setProfile: resource.set }}>{children}</ProfileContext>}
    </Load>
  );
}

export function useProfile(): ProfileState {
  const state = useContext(ProfileContext);
  if (!state) throw new Error("useProfile needs a ProfileProvider above it");
  return state;
}
