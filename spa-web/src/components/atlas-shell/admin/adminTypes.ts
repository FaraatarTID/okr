export type AdminTab = "cycles" | "users" | "teams" | "backup" | "audit" | "ai";

export type AdminUserDraft = {
  username: string;
  displayName: string;
  password: string;
  role: "admin" | "manager" | "member";
  managerId: string;
  teamId: string;
  mustChangePassword: boolean;
};

export type AdminTeamDraft = {
  name: string;
  description: string;
};

export type AdminResetDraft = {
  userId: string;
  newPassword: string;
  requireChange: boolean;
};

export type AdminCreateCycleDraft = {
  title: string;
  startDate: string;
  endDate: string;
  isActive: boolean;
  ownerManagerId: string;
};
