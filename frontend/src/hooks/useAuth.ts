import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getDemoAccount, getMe, login, logout } from "../api/auth.ts";

export const authKeys = {
  me: ["auth", "me"] as const,
  demo: ["auth", "demo"] as const,
};

export function useCurrentUser() {
  return useQuery({ queryKey: authKeys.me, queryFn: getMe, staleTime: Infinity });
}

export function useDemoAccount() {
  return useQuery({ queryKey: authKeys.demo, queryFn: getDemoAccount, staleTime: Infinity });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: login,
    onSuccess: (user) => {
      queryClient.setQueryData(authKeys.me, user);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: logout,
    onSettled: () => {
      // Önceki kullanıcının verisi önbellekte kalıp bir sonraki oturumda görünmesin.
      queryClient.clear();
      queryClient.setQueryData(authKeys.me, null);
    },
  });
}
