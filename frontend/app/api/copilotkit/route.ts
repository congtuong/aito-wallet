import {
  CopilotRuntime,
  createCopilotRuntimeHandler,
} from "@copilotkit/runtime/v2";
import { AgnoAgent } from "@ag-ui/agno";
import { NextRequest } from "next/server";

const AGENTS_URL = process.env.AGENTS_URL || "http://localhost:8001";

const runtime = new CopilotRuntime({
  agents: {
    "badminton-assistant": new AgnoAgent({
      url: `${AGENTS_URL}/agui`,
    }),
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
