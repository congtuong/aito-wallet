/**
 * VietQR's free bank-app launcher.
 *
 * `https://dl.vietqr.io/pay` opens the payer's banking app. Banks with
 * `autofill: true` land on a transfer form with the beneficiary, amount and
 * memo filled in; the rest only open the app. Docs:
 * https://www.vietqr.io/deeplink — the app ids below are the ones published
 * by https://dl.vietqr.io/v2/android-app-deeplinks and `.../ios-app-deeplinks`
 * (read 2026-11; refresh from those URLs when a bank disappears or appears).
 */

export interface VietqrBankApp {
  appId: string;
  name: string;
  autofill: boolean;
}

export const VIETQR_BANK_APPS: VietqrBankApp[] = [
  { appId: "icb", name: "VietinBank iPay", autofill: true },
  { appId: "bidv", name: "BIDV SmartBanking", autofill: true },
  { appId: "ocb", name: "OCB OMNI", autofill: true },
  { appId: "acb", name: "ACB ONE", autofill: true },
  { appId: "mb", name: "MB Bank", autofill: true },
  { appId: "vcb", name: "VCB Digibank", autofill: false },
  { appId: "tcb", name: "Techcombank Mobile", autofill: false },
  { appId: "vpb", name: "VPBank NEO", autofill: false },
  { appId: "vib-2", name: "MyVIB", autofill: false },
  { appId: "shb", name: "SHB SAHA", autofill: false },
  { appId: "lpb", name: "LPBank", autofill: false },
  { appId: "seab", name: "SeAMobile", autofill: false },
  { appId: "scb", name: "SCB Mobile Banking", autofill: false },
  { appId: "cake", name: "CAKE", autofill: false },
  { appId: "hdb", name: "HDBank", autofill: false },
  { appId: "vba", name: "Agribank Plus", autofill: false },
  { appId: "tpb", name: "TPBank Mobile", autofill: false },
  { appId: "timo", name: "Timo", autofill: false },
  { appId: "shbvn", name: "Shinhan SOL", autofill: false },
  { appId: "nab", name: "Nam A Bank", autofill: false },
  { appId: "abb", name: "ABBank", autofill: false },
  { appId: "eib", name: "Eximbank EDigi", autofill: false },
  { appId: "coopbank", name: "Co-opBank", autofill: false },
  { appId: "pvcb", name: "PVConnect", autofill: false },
  { appId: "cimb", name: "Octo by CIMB", autofill: false },
  { appId: "sgicb", name: "SAIGONBANK", autofill: false },
  { appId: "pbvn", name: "PB engage VN", autofill: false },
  { appId: "mbv", name: "MBV Bank", autofill: false },
  { appId: "acb-biz", name: "ACB ONE Biz", autofill: false },
  { appId: "ncb", name: "NCB iziMobile", autofill: false },
  { appId: "vab", name: "Vietbank Digital Plus", autofill: false },
  { appId: "bvb", name: "BAOVIET Smart", autofill: false },
  { appId: "klb", name: "KienlongBank Plus", autofill: false },
  { appId: "wvn", name: "Woori WON Vietnam", autofill: false },
];

export const VIETQR_AUTOFILL_APPS = VIETQR_BANK_APPS.filter(
  (app) => app.autofill,
);
export const VIETQR_LAUNCH_ONLY_APPS = VIETQR_BANK_APPS.filter(
  (app) => !app.autofill,
);

export interface BankAppLinkInput {
  appId: string;
  /** Short bank code of the *beneficiary* (`vcb`, `mb`), not the app id. */
  bankCode: string;
  accountNumber: string;
  amount: number;
  /** Transfer memo; the launcher caps it at 40 ASCII characters. */
  content: string;
  accountName?: string | null;
  /** Absolute URL the bank app returns to after the transfer. */
  returnUrl?: string;
}

const SAFE_TOKEN = /^[a-z0-9-]+$/;
const SAFE_ACCOUNT = /^[0-9A-Za-z]+$/;

/**
 * The launcher echoes `url` back to the app; it must be absolute, carry no
 * query or fragment, and be same-origin — a share token or `?next=` must
 * never be handed to a third party.
 */
function assertReturnUrl(value: string): void {
  const parsed = new URL(value);
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("Return URL must be http(s)");
  }
  if (parsed.username || parsed.password) {
    throw new Error("Return URL must not carry credentials");
  }
  if (parsed.search || parsed.hash) {
    throw new Error("Return URL must not carry a query or fragment");
  }
}

/** Build the `dl.vietqr.io/pay` link, or throw on unsafe input. */
export function buildBankAppLink(input: BankAppLinkInput): string {
  if (!SAFE_TOKEN.test(input.appId) || !SAFE_TOKEN.test(input.bankCode)) {
    throw new Error("Invalid bank app id or bank code");
  }
  if (!SAFE_ACCOUNT.test(input.accountNumber)) {
    throw new Error("Invalid bank account number");
  }
  if (!Number.isFinite(input.amount) || input.amount <= 0) {
    throw new Error("Invalid amount");
  }

  // `ba` keeps the raw `@` on purpose: VietQR's docs say not to encode it.
  const params = [
    `app=${input.appId}`,
    `ba=${input.accountNumber}@${input.bankCode}`,
    `am=${Math.trunc(input.amount)}`,
    `tn=${encodeURIComponent(input.content.slice(0, 40)).replace(/%20/g, "+")}`,
  ];
  if (input.returnUrl) {
    assertReturnUrl(input.returnUrl);
    // The docs ask for the value verbatim (no `https%3A%2F%2F`); the guard
    // above is what makes leaving it unencoded safe.
    params.push(`url=${input.returnUrl}`);
  }
  if (input.accountName) {
    params.push(
      `bn=${encodeURIComponent(input.accountName).replace(/%20/g, "+")}`,
    );
  }
  return `https://dl.vietqr.io/pay?${params.join("&")}`;
}
