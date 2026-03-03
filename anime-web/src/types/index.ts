export interface User {
  id: number;
  email: string;
  username: string;
  role: string;
  created_at: string;
}

export interface Project {
  id: number;
  user_id: number;
  title: string;
  novel_url: string | null;
  cover_image_url: string | null;
  synopsis: string | null;
  settings_json: Record<string, unknown> | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Chapter {
  id: number;
  project_id: number;
  chapter_number: number;
  title: string | null;
  word_count: number;
  status: string;
  created_at: string;
}

export interface Character {
  id: number;
  project_id: number;
  name: string;
  aliases_json: string[] | null;
  role: string;
  gender: string | null;
  age_category: string | null;
  visual_prompt: string | null;
  reference_image_path: string | null;
  voice_config_json: Record<string, unknown> | null;
  created_at: string;
}

export interface Episode {
  id: number;
  project_id: number;
  episode_number: number;
  title: string | null;
  chapter_ids_json: number[] | null;
  duration_seconds: number | null;
  video_path: string | null;
  status: string;
  created_at: string;
}

export interface GenerationJob {
  id: number;
  project_id: number;
  episode_id: number | null;
  status: string;
  current_stage: string | null;
  progress_pct: number;
  progress_detail: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface ProjectListResponse {
  projects: Project[];
  total: number;
}
