import { Navigate, Outlet } from "react-router";

import { useCurrentUser } from "../hooks/useAuth.ts";
import { homePathFor } from "../lib/constants.ts";

/** RequireAuth'un içinde kullanılır; ilan ve CV değerlendirme sayfaları kullanıcınındır (admin yönlenir). */
export function RequireMember() {
  const { data: user } = useCurrentUser();
  if (user && user.role !== "member") {
    return <Navigate to={homePathFor(user.role)} replace />;
  }
  return <Outlet />;
}
