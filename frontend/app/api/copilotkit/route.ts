import {
  CopilotRuntime,
  createCopilotRuntimeHandler,
} from "@copilotkit/runtime/v2";
import { AgnoAgent } from "@ag-ui/agno";
import { NextRequest } from "next/server";

const AGENTS_URL = process.env.AGENTS_URL || "http://localhost:8001";

/**
 * CopilotKit 1.74 added `pendingInterrupts` to its AbstractAgent contract for
 * HITL flow support. The @ag-ui/agno SDK at 0.0.6 does not implement it yet.
 * The runtime contract is unchanged for this app (no interrupts used yet);
 * the cast is purely a type-level bridge. Drop it once @ag-ui/agno exposes
 * pendingInterrupts.
 */
const agnoAgent = new AgnoAgent({
  url: `${AGENTS_URL}/agui`,
});

const runtime = new CopilotRuntime({
  agents: {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    "badminton-assistant": agnoAgent as any,
  },
});

const handlerSingle = createCopilotRuntimeHandler({
  runtime,
  basePath: "/api/copilotkit",
  mode: "single-route",
});

const handlerMulti = createCopilotRuntimeHandler({
  runtime,
  basePath: "/api/copilotkit",
  mode: "multi-route",
});

export const POST = async (req: NextRequest) => {
  try {
    console.log("[CopilotKit] Handling POST request:", req.url);
    const res = await handlerSingle(req);
    console.log("[CopilotKit] Response status:", res.status);
    return res;
  } catch (error) {
    console.error("[CopilotKit] Error in POST handler:", error);
    return new Response(JSON.stringify({ error: "Internal Server Error" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
};

export const GET = async (req: NextRequest) => {
  const url = new URL(req.url);
  if (url.pathname.endsWith("/info")) {
    return handlerMulti(req);
  }
  return new Response("Not Found", { status: 404 });
};
