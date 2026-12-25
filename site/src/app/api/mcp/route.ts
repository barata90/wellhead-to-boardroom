import { createMcpHandler } from 'mcp-handler';
import { call, tools, type ToolName } from '@/lib/tools';

// A read-only Model Context Protocol server over the published KPIs. Copilot, VS Code and other clients connect to
// /api/mcp without a login, because the data is synthetic and pay is left out.
const handler = createMcpHandler(
  (server) => {
    for (const [name, tool] of Object.entries(tools)) {
      server.registerTool(
        name,
        { title: tool.title, description: tool.description, inputSchema: tool.input, annotations: { readOnlyHint: true, openWorldHint: false } },
        async (args: unknown) => {
          const result = call(name as ToolName, args);
          return result.ok
            ? { content: [{ type: 'text' as const, text: JSON.stringify(result.data) }], structuredContent: result.data as Record<string, unknown> }
            : { content: [{ type: 'text' as const, text: result.message }], isError: true };
        },
      );
    }
  },
  {
    serverInfo: { name: 'sambuk-energy-kpis', version: '1.0.0' },
    instructions: 'KPIs of Sambuk Energy, a fictional upstream gas company. All data is synthetic. Quote the definition and the owner of a metric when you report its value, and check data_quality_status before you call a number final.',
  },
);

export { handler as GET, handler as POST, handler as DELETE };
