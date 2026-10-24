"use client";

import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { Textarea } from "@/components/events/ui/textarea";
import type { EventFormState } from "./event-modal-types";

export function EventFormFields({
  form,
  setForm,
  readOnly,
  isMutating,
  error,
  t,
}: {
  form: EventFormState;
  setForm: (next: EventFormState) => void;
  readOnly: boolean;
  isMutating: boolean;
  error: string | null;
  t: (k: string) => string;
}) {
  return (
    <div className="rounded-xl border border-border bg-background/60 p-4 space-y-4">
      <div className="space-y-1.5">
        <Label
          htmlFor="ev-title"
          className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
        >
          {t("events.form.title")}
          {!readOnly && " *"}
        </Label>
        <Input
          id="ev-title"
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          disabled={readOnly || isMutating}
          required
          maxLength={200}
          className="bg-background h-10"
        />
      </div>

      {!readOnly && (
        <div className="space-y-1.5">
          <Label
            htmlFor="ev-desc"
            className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
          >
            {t("events.form.description")}
          </Label>
          <Textarea
            id="ev-desc"
            value={form.description}
            onChange={(e) =>
              setForm({ ...form, description: e.target.value })
            }
            disabled={isMutating}
            rows={3}
            className="bg-background text-sm resize-none"
            placeholder="—"
          />
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label
            htmlFor="ev-start"
            className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
          >
            {t("events.form.startTime")}
          </Label>
          <Input
            id="ev-start"
            type="datetime-local"
            value={form.start_time}
            onChange={(e) =>
              setForm({ ...form, start_time: e.target.value })
            }
            disabled={readOnly || isMutating}
            className="bg-background h-10 text-sm tabular-nums"
          />
        </div>
        <div className="space-y-1.5">
          <Label
            htmlFor="ev-end"
            className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
          >
            {t("events.form.endTime")}
          </Label>
          <Input
            id="ev-end"
            type="datetime-local"
            value={form.end_time}
            onChange={(e) => setForm({ ...form, end_time: e.target.value })}
            disabled={readOnly || isMutating}
            className="bg-background h-10 text-sm tabular-nums"
          />
        </div>
      </div>

      <div className="space-y-1.5">
        <Label
          htmlFor="ev-loc"
          className="text-xs uppercase tracking-wide text-muted-foreground font-medium"
        >
          {t("events.form.location")}
        </Label>
        <Input
          id="ev-loc"
          value={form.location}
          onChange={(e) => setForm({ ...form, location: e.target.value })}
          disabled={readOnly || isMutating}
          maxLength={200}
          className="bg-background h-10"
        />
      </div>

      {error && (
        <p
          className="text-sm text-destructive bg-destructive/10 border border-destructive/20 rounded-md px-3 py-2"
          role="alert"
        >
          {error}
        </p>
      )}
    </div>
  );
}
