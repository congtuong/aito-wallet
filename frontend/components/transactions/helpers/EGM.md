# Transactions Helpers

## Overview
Small helper that recognises the "bank configuration is missing" failure so
the transaction and settlement flows can show a setup prompt instead of a
generic error.

## Interface
- `isMissingBankConfigError(error: unknown)` — returns `true` when the error
  describes a missing bank transfer configuration.

## Invariants
- The helper only inspects real `Error` instances; a non-`Error` value (a
  string, `null`, a plain object) is never treated as a bank-config problem.
- The match is case-insensitive and recognises both server messages in use:
  "no bank transfer configuration found" and "receiver must have bank info".
- The helper classifies an error; it never swallows it. The caller still
  handles the failure path.
- The helper is pure and performs no network or storage work.

## Side Effects
- None. Pure predicate over an error value.

## Verification
- Run: `cd frontend && bun test`
