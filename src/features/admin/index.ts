export const ADMIN_FEATURE_ID = "admin";

export type AdminFeatureMeta = {
  id: typeof ADMIN_FEATURE_ID;
  enabled: boolean;
};

export function getAdminFeatureMeta(): AdminFeatureMeta {
  return {
    id: ADMIN_FEATURE_ID,
    enabled: true,
  };
}
