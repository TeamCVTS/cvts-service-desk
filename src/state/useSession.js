import { useCallback, useEffect, useState } from "react";

/**
 * Demo role selection.
 *
 * This is NOT authentication. It is a frontend-only workspace gate for the
 * prototype. The value is only used to decide which demo workspace the user
 * lands in; it has no bearing on what the UI can do inside that workspace.
 *
 * The role is kept in sessionStorage (not localStorage) on purpose so that
 * each new browser session starts at the role-selection screen. Ticket data
 * remains in localStorage under `cvts-service-desk-tickets` — see
 * `src/state/useTickets.js`.
 */
const ROLE_STORAGE_KEY = "cvts-service-desk-role";

const VALID_ROLES = [
  "Requester",
  "Service desk agent",
  "Group lead / Manager",
  "Administrator",
];

function loadRole() {
  try {
    const saved = window.sessionStorage.getItem(ROLE_STORAGE_KEY);
    return VALID_ROLES.includes(saved) ? saved : null;
  } catch (error) {
    console.error("Unable to read saved demo role from session storage.", error);
    return null;
  }
}

export function useSession() {
  const [role, setRoleState] = useState(loadRole);

  useEffect(() => {
    try {
      if (role === null) {
        window.sessionStorage.removeItem(ROLE_STORAGE_KEY);
      } else {
        window.sessionStorage.setItem(ROLE_STORAGE_KEY, role);
      }
    } catch (error) {
      console.error("Unable to save demo role to session storage.", error);
    }
  }, [role]);

  const setRole = useCallback((nextRole) => {
    if (!VALID_ROLES.includes(nextRole)) return;
    setRoleState(nextRole);
  }, []);

  const clearRole = useCallback(() => {
    setRoleState(null);
  }, []);

  return { role, setRole, clearRole };
}