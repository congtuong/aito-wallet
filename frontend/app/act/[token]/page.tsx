"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";

import { actionApi, type ActionPreview } from "@/lib/api/actions";
import { ApiError } from "@/lib/api/http";

const LABELS: Record<ActionPreview["action"], string> = {
  approve: "Xác nhận",
  reject: "Từ chối",
  confirm: "Xác nhận đã nhận tiền",
  join: "Tham gia",
  decline: "Từ chối",
};

function failureMessage(error: unknown): string {
  const code = error instanceof ApiError ? (error.code ?? "") : "";
  switch (code) {
    case "action_token_invalid":
      return "Liên kết không hợp lệ.";
    case "action_token_expired":
      return "Liên kết đã hết hạn. Vui lòng mở ứng dụng CourtPay để xử lý.";
    case "action_already_used":
      return "Hành động này đã được xử lý trước đó.";
    case "action_superseded":
      return "Nội dung đã thay đổi kể từ khi thông báo được gửi. Vui lòng mở ứng dụng CourtPay để xem bản mới.";
    case "action_actor_invalid":
      return "Tài khoản không còn quyền thực hiện hành động này.";
    default:
      return "Không thể xử lý liên kết này.";
  }
}

export default function ActionPage() {
  const params = useParams<{ token: string }>();
  const token = params.token;
  const [preview, setPreview] = useState<ActionPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    let cancelled = false;
    actionApi
      .preview(token)
      .then((data) => {
        if (!cancelled) setPreview(data);
      })
      .catch((err) => {
        if (!cancelled) setError(failureMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const run = useCallback(async () => {
    setBusy(true);
    try {
      await actionApi.run(token);
      setDone(true);
    } catch (err) {
      setError(failureMessage(err));
    } finally {
      setBusy(false);
    }
  }, [token]);

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-4 p-6">
      <h1 className="text-lg font-semibold">CourtPay</h1>

      {error ? (
        <p className="text-sm text-red-600" role="alert">
          {error}
        </p>
      ) : done ? (
        <p className="text-sm">Đã ghi nhận. Bạn có thể đóng trang này.</p>
      ) : preview ? (
        <>
          <p className="text-sm text-muted-foreground">{preview.message}</p>
          <dl className="grid grid-cols-[auto_1fr] gap-x-2 text-sm">
            <dt className="text-muted-foreground">Thông báo</dt>
            <dd>{preview.title}</dd>
            <dt className="text-muted-foreground">Người nhận</dt>
            <dd>{preview.member_name}</dd>
            {preview.depositor_name ? (
              <>
                <dt className="text-muted-foreground">Người nộp</dt>
                <dd>{preview.depositor_name}</dd>
              </>
            ) : null}
          </dl>
          {preview.description ? (
            <div className="rounded-md border border-amber-300 bg-amber-50 p-3 dark:border-amber-800 dark:bg-amber-950">
              <p className="text-xs font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-400">
                Nút này sẽ làm gì
              </p>
              <p className="mt-1 text-sm text-amber-900 dark:text-amber-100">
                {preview.description}
              </p>
            </div>
          ) : null}
          <button
            type="button"
            onClick={run}
            disabled={busy}
            className="rounded-md bg-emerald-600 px-4 py-3 text-sm font-semibold text-white disabled:opacity-60"
          >
            {busy ? "Đang xử lý…" : LABELS[preview.action]}
          </button>
          <p className="text-xs text-muted-foreground">
            Nút này có hiệu lực 30 ngày kể từ khi thông báo được gửi. Quá hạn
            hoặc nếu nội dung đã thay đổi, vui lòng mở ứng dụng CourtPay.
          </p>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">Đang tải…</p>
      )}
    </main>
  );
}
