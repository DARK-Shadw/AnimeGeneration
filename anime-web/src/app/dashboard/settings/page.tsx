"use client";
import { useState } from "react";
import { useAuthStore } from "@/stores/authStore";
import { User, Key, Bell } from "lucide-react";

export default function SettingsPage() {
  const { user } = useAuthStore();
  const [saved, setSaved] = useState(false);

  const handleSave = () => {
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="max-w-2xl">
      <h1 className="text-3xl font-bold mb-2">Settings</h1>
      <p className="text-text-secondary mb-8">Manage your account and preferences</p>

      {/* Profile Section */}
      <div className="bg-bg-card border border-border rounded-2xl p-6 mb-6">
        <div className="flex items-center gap-3 mb-5">
          <User className="w-5 h-5 text-accent-blue" />
          <h2 className="text-lg font-semibold">Profile</h2>
        </div>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Username
            </label>
            <input
              type="text"
              defaultValue={user?.username || ""}
              disabled
              className="w-full bg-bg-primary border border-border rounded-lg px-4 py-3
                         text-text-primary opacity-60 cursor-not-allowed"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-text-secondary mb-1.5">
              Email
            </label>
            <input
              type="email"
              defaultValue={user?.email || ""}
              disabled
              className="w-full bg-bg-primary border border-border rounded-lg px-4 py-3
                         text-text-primary opacity-60 cursor-not-allowed"
            />
          </div>
        </div>
      </div>

      {/* API Keys Section */}
      <div className="bg-bg-card border border-border rounded-2xl p-6 mb-6">
        <div className="flex items-center gap-3 mb-5">
          <Key className="w-5 h-5 text-accent-purple" />
          <h2 className="text-lg font-semibold">API Keys</h2>
        </div>
        <p className="text-text-secondary text-sm mb-4">
          API keys are configured on the server via the .env file. Contact the
          admin to update keys.
        </p>
        <div className="space-y-3">
          {["HuggingFace", "NVIDIA NIM", "Google Gemini"].map((service) => (
            <div
              key={service}
              className="flex items-center justify-between bg-bg-primary rounded-lg px-4 py-3"
            >
              <span className="text-sm font-medium">{service}</span>
              <span className="text-xs text-green-400 bg-green-400/10 px-2 py-1 rounded">
                Configured
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Preferences */}
      <div className="bg-bg-card border border-border rounded-2xl p-6">
        <div className="flex items-center gap-3 mb-5">
          <Bell className="w-5 h-5 text-accent-cyan" />
          <h2 className="text-lg font-semibold">Preferences</h2>
        </div>
        <div className="space-y-4">
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-sm font-medium">Default art style</span>
            <select className="bg-bg-primary border border-border rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-accent-blue">
              <option>Standard Anime</option>
              <option>Dark Fantasy</option>
              <option>Slice of Life</option>
              <option>Action</option>
              <option>Romance</option>
            </select>
          </label>
          <label className="flex items-center justify-between cursor-pointer">
            <span className="text-sm font-medium">Default episode length</span>
            <select className="bg-bg-primary border border-border rounded-lg px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-accent-blue">
              <option>Short (~2 min)</option>
              <option>Standard (~4 min)</option>
              <option>Full (~8 min)</option>
            </select>
          </label>
        </div>
        <button
          onClick={handleSave}
          className="mt-5 px-5 py-2.5 bg-accent-blue text-white font-medium rounded-lg
                     hover:bg-accent-blue/90 transition-all"
        >
          {saved ? "Saved!" : "Save Preferences"}
        </button>
      </div>
    </div>
  );
}
