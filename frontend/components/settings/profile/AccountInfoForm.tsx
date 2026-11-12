"use client";

interface AccountInfoFormProps {
  initialName: string;
  initialEmail: string;
  initialPhone: string;
  t: (key: string) => string;
}

/**
 * Read-only personal details.
 *
 * The backend exposes only GET `/api/auth/me` for the caller's name, email and
 * phone — there is no profile update route — so this surface must not offer an
 * editable form. Showing a save button here would fake a write that never
 * leaves the browser.
 */
export function AccountInfoForm({
  initialName,
  initialEmail,
  initialPhone,
  t,
}: AccountInfoFormProps) {
  const rows = [
    { labelKey: "profile.accountInfo.name", value: initialName },
    { labelKey: "profile.accountInfo.email", value: initialEmail },
    { labelKey: "profile.accountInfo.phone", value: initialPhone },
  ];

  return (
    <div className="space-y-3">
      {rows.map((row) => (
        <div
          key={row.labelKey}
          className="flex items-center justify-between gap-4 border-b py-2 last:border-b-0"
        >
          <span className="text-sm text-muted-foreground">
            {t(row.labelKey)}
          </span>
          <span className="break-all text-right text-sm text-foreground">
            {row.value || "—"}
          </span>
        </div>
      ))}
      <p className="pt-1 text-xs text-muted-foreground">
        {t("profile.accountInfo.readOnly")}
      </p>
    </div>
  );
}
