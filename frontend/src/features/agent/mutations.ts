import { useMutation } from "@tanstack/react-query";
import { sendChat } from "./api";
export const useAskAtlas = () =>
  useMutation({ mutationKey: ["agent", "chat"], mutationFn: sendChat });
