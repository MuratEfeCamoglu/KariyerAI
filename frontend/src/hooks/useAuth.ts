import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import {
  getMe,
  login,
  loginWithAccessKey,
  logout,
  register,
  rotateAccessKey,
  startGuest,
} from "../api/auth.ts";
import type { User } from "../types/user.ts";

export const authKeys = {
  me: ["auth", "me"] as const,
};

/** Oturum başka bir kullanıcıya geçtiğinde öncekinin verisi önbellekte kalıp görünmesin. */
function switchSession(queryClient: QueryClient, user: User | null) {
  queryClient.clear();
  queryClient.setQueryData(authKeys.me, user);
}

export function useCurrentUser() {
  return useQuery({ queryKey: authKeys.me, queryFn: getMe, staleTime: Infinity });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: login,
    onSuccess: (user) => {
      switchSession(queryClient, user);
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: register,
    onSuccess: (user) => {
      // Misafir hesaba dönüşünce aynı kullanıcı kalır; veriler geçerliliğini korur.
      queryClient.setQueryData(authKeys.me, user);
    },
  });
}

export function useStartGuest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: startGuest,
    onSuccess: (session) => {
      switchSession(queryClient, session.user);
    },
  });
}

export function useAccessKeyLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: loginWithAccessKey,
    onSuccess: (user) => {
      switchSession(queryClient, user);
    },
  });
}

export function useRotateAccessKey() {
  return useMutation({ mutationFn: rotateAccessKey });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: logout,
    onSettled: () => {
      switchSession(queryClient, null);
    },
  });
}
