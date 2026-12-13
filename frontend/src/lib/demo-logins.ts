/**
 * Demo logins shown on the login page. Single frontend source; mirrors
 * backend/app/seed_data/personas.py and SEED_DEFAULT_PASSWORD in backend/dev.env.
 * Local/dev/test only: the hints are hidden in production builds.
 */
export interface DemoLogin {
  loginName: string;
  displayName: string;
  roleLabel: string;
}

export const DEMO_PASSWORD = 'ChangeMe!2026Demo';

export const DEMO_LOGINS: readonly DemoLogin[] = [
  { loginName: 'anita.rao', displayName: 'Anita Rao', roleLabel: 'Supplier user (Northwind Precision Components Pvt Ltd)' },
  { loginName: 'ravi.kulkarni', displayName: 'Ravi Kulkarni', roleLabel: 'Supplier user (Lakshmi Packaging Works)' },
  { loginName: 'meera.iyer', displayName: 'Meera Iyer', roleLabel: 'Procurement coordinator' },
  { loginName: 'farah.khan', displayName: 'Farah Khan', roleLabel: 'Finance/tax reviewer' },
  { loginName: 'kiran.shah', displayName: 'Kiran Shah', roleLabel: 'Compliance/Risk reviewer' },
  { loginName: 'rahul.menon', displayName: 'Rahul Menon', roleLabel: 'Operations (control-room user)' },
  { loginName: 'sana.owner', displayName: 'Sana Owner', roleLabel: 'System owner' },
  { loginName: 'arjun.audit', displayName: 'Arjun Audit', roleLabel: 'Audit reviewer' },
  { loginName: 'admin', displayName: 'Portal Administrator', roleLabel: 'Administrator' },
];
