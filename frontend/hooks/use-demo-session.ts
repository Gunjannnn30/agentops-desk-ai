"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast } from "@/components/providers";

export function useDemoSession() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const sessionQuery = useQuery({
    queryKey: ["demo-session"],
    queryFn: () => api.startDemoSession(),
    staleTime: 5 * 60 * 1000,
    retry: 2,
  });

  const resetMutation = useMutation({
    mutationFn: () => api.resetDemo(),
    onSuccess: () => {
      queryClient.invalidateQueries();
      toast({
        title: "Demo workspace reset",
        description: "All fictional tickets, policies, and orders have been restored.",
        variant: "success",
      });
    },
    onError: (err: Error) => {
      toast({
        title: "Reset failed",
        description: err.message,
        variant: "error",
      });
    },
  });

  return {
    session: sessionQuery.data,
    isLoading: sessionQuery.isLoading,
    error: sessionQuery.error as Error | null,
    retry: () => sessionQuery.refetch(),
    resetDemo: () => resetMutation.mutate(),
    isResetting: resetMutation.isPending,
  };
}
