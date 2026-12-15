/** Mirrors backend schemas/auth_schemas.py. */
export interface UserAccount {
  user_id: string;
  login_name: string;
  display_name: string;
  user_type: string;
  base_role: string;
  supplier_org_id: string | null;
  access_status: string;
  password_changed_at: string | null;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LoginRequest {
  login_name: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  inactivity_timeout_seconds: number | null;
  user: UserAccount;
}
