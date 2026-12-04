import { showConfirmDialog } from "vant";

export interface ConfirmOptions {
  title: string;
  message: string;
  confirmText?: string;
  danger?: boolean;
}

export function useConfirm() {
  return async function confirm(options: ConfirmOptions): Promise<boolean> {
    try {
      await showConfirmDialog({
        title: options.title,
        message: options.message,
        confirmButtonText: options.confirmText ?? "明确确认",
        ...(options.danger ? { confirmButtonColor: "#c96a5a" } : {}),
      });
      return true;
    } catch {
      return false;
    }
  };
}