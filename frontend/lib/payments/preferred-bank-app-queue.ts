/**
 * Serialises the payer's banking-app preference writes.
 *
 * A member can change the picker twice before the first PATCH resolves
 * (MB → VCB). Two unordered requests could land in the opposite order and
 * leave the database on the stale app, so writes for one user go through this
 * queue: one in flight, the latest choice coalesced behind it, and the saved
 * default only moves when the server acknowledges it.
 *
 * A failed write is retried once; the queue keeps the requested value, so a
 * later attempt for the same value is not skipped.
 */

export interface PreferredBankAppSaveOptions {
  /** The default currently known to be saved (from the session). */
  acked: string | null;
  send: (appId: string) => Promise<{ preferred_bank_app: string | null }>;
  /** Called only after the server confirms a value. */
  onAck: (appId: string | null) => void;
}

interface QueueState extends PreferredBankAppSaveOptions {
  desired: string | null;
  running: boolean;
}

const queues = new Map<string, QueueState>();

const MAX_ATTEMPTS = 2;

export function enqueuePreferredBankAppSave(
  userId: string,
  appId: string,
  options: PreferredBankAppSaveOptions,
): void {
  if (!appId) return;

  const existing = queues.get(userId);
  if (existing) {
    existing.send = options.send;
    existing.onAck = options.onAck;
    existing.desired = appId;
    if (!existing.running) {
      // The session may have changed elsewhere (Profile save, another tab).
      existing.acked = options.acked;
      void drain(userId, existing);
    }
    return;
  }

  const state: QueueState = {
    ...options,
    desired: appId,
    running: true,
  };
  queues.set(userId, state);
  void drain(userId, state);
}

async function drain(userId: string, state: QueueState): Promise<void> {
  state.running = true;

  while (state.desired !== null && state.desired !== state.acked) {
    const value = state.desired;
    let acknowledged: string | null = null;
    let saved = false;

    for (let attempt = 0; attempt < MAX_ATTEMPTS && !saved; attempt += 1) {
      try {
        const response = await state.send(value);
        acknowledged = response?.preferred_bank_app ?? null;
        saved = true;
      } catch {
        // Retry once, then leave the value queued for the next attempt.
      }
    }

    if (!saved) break;

    state.acked = acknowledged;
    // Follow the server's answer for the value we just sent; only a pick
    // that arrived while this write was in flight should trigger another
    // write.
    if (state.desired === value) state.desired = acknowledged;
    state.onAck(acknowledged);
    // `desired` may have moved while this write was in flight; the loop
    // sends the newest value next.
  }

  state.running = false;
  if (state.desired === state.acked) {
    queues.delete(userId);
  }
}
