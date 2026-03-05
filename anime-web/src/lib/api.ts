export const API_BASE = "http://127.0.0.1:8000";

class ApiClient {
  private accessToken: string | null = null;

  setToken(token: string | null) {
    this.accessToken = token;
  }

  getToken(): string | null {
    return this.accessToken;
  }

  private async request<T>(
    path: string,
    options: RequestInit = {}
  ): Promise<T> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string>),
    };

    if (this.accessToken) {
      headers["Authorization"] = `Bearer ${this.accessToken}`;
    }

    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      credentials: "include",
    });

    if (res.status === 401 && this.accessToken) {
      // Try refresh
      const refreshed = await this.refresh();
      if (refreshed) {
        headers["Authorization"] = `Bearer ${this.accessToken}`;
        const retry = await fetch(`${API_BASE}${path}`, {
          ...options,
          headers,
          credentials: "include",
        });
        if (!retry.ok) throw new Error(await retry.text());
        if (retry.status === 204) return null as T;
        return retry.json();
      }
      throw new Error("Session expired");
    }

    if (!res.ok) {
      const error = await res.text();
      throw new Error(error);
    }

    if (res.status === 204) return null as T;
    return res.json();
  }

  // Auth
  async register(email: string, username: string, password: string) {
    return this.request<{ id: number; email: string; username: string }>(
      "/api/auth/register",
      { method: "POST", body: JSON.stringify({ email, username, password }) }
    );
  }

  async login(email: string, password: string) {
    const data = await this.request<{ access_token: string }>(
      "/api/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) }
    );
    this.accessToken = data.access_token;
    return data;
  }

  async refresh(): Promise<boolean> {
    try {
      const res = await fetch(`${API_BASE}/api/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) return false;
      const data = await res.json();
      this.accessToken = data.access_token;
      return true;
    } catch {
      return false;
    }
  }

  async logout() {
    await this.request("/api/auth/logout", { method: "POST" });
    this.accessToken = null;
  }

  async me() {
    return this.request<{
      id: number;
      email: string;
      username: string;
      role: string;
    }>("/api/auth/me");
  }

  // Projects
  async getProjects(skip = 0, limit = 20) {
    return this.request<{
      projects: import("@/types").Project[];
      total: number;
    }>(`/api/projects?skip=${skip}&limit=${limit}`);
  }

  async createProject(data: {
    title: string;
    novel_url?: string;
    synopsis?: string;
  }) {
    return this.request<import("@/types").Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify(data),
    });
  }

  async getProject(id: number) {
    return this.request<import("@/types").Project>(`/api/projects/${id}`);
  }

  async updateProject(
    id: number,
    data: Partial<import("@/types").Project>
  ) {
    return this.request<import("@/types").Project>(`/api/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    });
  }

  async deleteProject(id: number) {
    return this.request<null>(`/api/projects/${id}`, { method: "DELETE" });
  }

  // Chapters
  async getChapters(projectId: number) {
    return this.request<import("@/types").Chapter[]>(
      `/api/projects/${projectId}/chapters`
    );
  }

  async createChapters(
    projectId: number,
    chapters: { chapter_number: number; title?: string; source_text: string }[]
  ) {
    return this.request<import("@/types").Chapter[]>(
      `/api/projects/${projectId}/chapters/bulk`,
      { method: "POST", body: JSON.stringify(chapters) }
    );
  }

  // Characters
  async getCharacters(projectId: number) {
    return this.request<import("@/types").Character[]>(
      `/api/projects/${projectId}/characters`
    );
  }

  // Episodes
  async getEpisodes(projectId: number) {
    return this.request<import("@/types").Episode[]>(
      `/api/projects/${projectId}/episodes`
    );
  }

  // Generation
  async startGeneration(projectId: number, episodeId?: number) {
    return this.request<import("@/types").GenerationJob>(
      `/api/projects/${projectId}/generate`,
      {
        method: "POST",
        body: JSON.stringify({ episode_id: episodeId }),
      }
    );
  }

  async getJobs(projectId: number) {
    return this.request<import("@/types").GenerationJob[]>(
      `/api/projects/${projectId}/generate/jobs`
    );
  }

  async getProjectImages(projectId: number) {
    return this.request<string[]>(
      `/api/projects/${projectId}/assets/images`
    );
  }

  async retryGeneration(projectId: number) {
    return this.request<import("@/types").GenerationJob>(
      `/api/projects/${projectId}/generate/retry`,
      { method: "POST" }
    );
  }

  // Novels
  async searchNovels(query: string) {
    return this.request<{ title: string; url: string; source: string }[]>(
      `/api/novels/search?q=${encodeURIComponent(query)}`
    );
  }

  async resolveNovelUrl(url: string) {
    return this.request<{
      title: string;
      author: string | null;
      cover_url: string | null;
      synopsis: string | null;
      chapters: { number: number; title: string; url: string }[];
      source: string;
    }>("/api/novels/resolve-url", {
      method: "POST",
      body: JSON.stringify({ url }),
    });
  }

  async uploadPdf(file: File) {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(`${this.getBaseUrl()}/api/novels/upload-pdf`, {
      method: "POST",
      headers: this.getToken()
        ? { Authorization: `Bearer ${this.getToken()}` }
        : {},
      body: formData,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<
      { number: number; title: string; text: string }[]
    >;
  }

  private getBaseUrl() {
    return "http://127.0.0.1:8000";
  }
}

export const api = new ApiClient();
