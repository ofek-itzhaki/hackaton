import { useMutation } from "@tanstack/react-query";
import { askInfrastructure, runNextCheck, sendChat } from "./api";
export const useAskAtlas = () =>
  useMutation({ mutationKey: ["agent", "chat"], mutationFn: sendChat });
export const useAskInfrastructure = () =>
  useMutation({
    mutationKey: ["agent", "infrastructure"],
    mutationFn: askInfrastructure,
  });
export const useRunNextCheck = () =>
  useMutation({
    mutationKey: ["agent", "next-check"],
    mutationFn: runNextCheck,
  });
