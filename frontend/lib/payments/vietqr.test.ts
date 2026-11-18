import { describe, expect, it } from "bun:test";

import { buildBankAppLink } from "./vietqr";

describe("buildBankAppLink", () => {
  it("addresses the beneficiary as account@bank-code and keeps the raw @", () => {
    const link = buildBankAppLink({
      appId: "mb",
      bankCode: "vcb",
      accountNumber: "113366668888",
      amount: 790000,
      content: "BM0123456789ABCDEF0123456789ABCDEF",
      accountName: "NGUYEN VAN A",
      returnUrl: "https://app.example/t/1/share/overview",
    });

    expect(link.startsWith("https://dl.vietqr.io/pay?")).toBe(true);
    expect(link).toContain("app=mb");
    expect(link).toContain("ba=113366668888@vcb");
    expect(link).toContain("am=790000");
    expect(link).toContain("tn=BM0123456789ABCDEF0123456789ABCDEF");
    // VietQR wants the return URL verbatim, and it must carry no query/fragment.
    expect(link).toContain("url=https://app.example/t/1/share/overview");
    expect(link).not.toContain("url=https%3A%2F%2F");
    expect(link).toContain("bn=NGUYEN+VAN+A");
  });

  it("caps the memo at the launcher's 40 characters", () => {
    const link = buildBankAppLink({
      appId: "ocb",
      bankCode: "mb",
      accountNumber: "2000",
      amount: 1000,
      content: "X".repeat(60),
    });
    expect(link).toContain(`tn=${"X".repeat(40)}`);
    expect(link).not.toContain("X".repeat(41));
  });

  it("rejects unsafe tokens instead of building a broken link", () => {
    expect(() =>
      buildBankAppLink({
        appId: "mb&am=1",
        bankCode: "vcb",
        accountNumber: "1",
        amount: 1,
        content: "x",
      }),
    ).toThrow();
    expect(() =>
      buildBankAppLink({
        appId: "mb",
        bankCode: "vcb",
        accountNumber: "1@evil",
        amount: 1,
        content: "x",
      }),
    ).toThrow();
    expect(() =>
      buildBankAppLink({
        appId: "mb",
        bankCode: "vcb",
        accountNumber: "1",
        amount: 0,
        content: "x",
      }),
    ).toThrow();
  });

  it("refuses a return URL with a query, fragment or credentials", () => {
    for (const returnUrl of [
      "https://app.example/return?token=secret",
      "https://app.example/return#frag",
      "https://user:pass@app.example/return",
      "javascript:alert(1)",
    ]) {
      expect(() =>
        buildBankAppLink({
          appId: "mb",
          bankCode: "vcb",
          accountNumber: "1",
          amount: 1,
          content: "x",
          returnUrl,
        }),
      ).toThrow();
    }
  });
});
