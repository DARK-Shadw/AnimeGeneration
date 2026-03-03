import { create } from "zustand";
import { api } from "@/lib/api";
import type { User } from "@/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  initialized: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (
    email: string,
    username: string,
    password: string
  ) => Promise<void>;
  logout: () => Promise<void>;
  init: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  loading: false,
  initialized: false,

  init: async () => {
    try {
      const refreshed = await api.refresh();
      if (refreshed) {
        const user = await api.me();
        set({ user: user as User, initialized: true });
      } else {
        set({ initialized: true });
      }
    } catch {
      set({ initialized: true });
    }
  },

  login: async (email: string, password: string) => {
    set({ loading: true });
    try {
      await api.login(email, password);
      const user = await api.me();
      set({ user: user as User, loading: false });
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  register: async (email: string, username: string, password: string) => {
    set({ loading: true });
    try {
      await api.register(email, username, password);
      await api.login(email, password);
      const user = await api.me();
      set({ user: user as User, loading: false });
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  logout: async () => {
    await api.logout();
    set({ user: null });
  },
}));
