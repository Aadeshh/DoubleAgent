"""MCP server exposing a `Sandbox` to agents as five tools.

Uses mcp 2.x's `MCPServer`, the successor of v1's `FastMCP` (same decorator API).
List results go over the wire as one newline-joined text block.
"""

from collections.abc import Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from doubleagent.sandbox.base import (
    AGENT_SAMPLE_ID,
    MAX_PATTERN_CHARS,
    MAX_READ_LINES,
    MAX_SEARCH_RESULTS,
    Sandbox,
    SandboxError,
    agent_report,
)
from doubleagent.schemas import BehaviorReport, RunParams

DEFAULT_PARAMS = RunParams()


def _lines_or(lines: list[str], empty: str) -> str:
    return "\n".join(lines) or empty


def make_server(sandbox: Sandbox, *, bound_id: str | None = None) -> MCPServer:
    server = MCPServer("doubleagent-sandbox")

    def resolve(sample_id: str) -> str:
        if bound_id is None:
            return sample_id  # Standalone MCP clients address samples directly.
        if sample_id != AGENT_SAMPLE_ID:
            raise ToolError("use sample_id current")
        return bound_id

    def call[T](fn: Callable[[], T]) -> T:
        """Expose sandbox refusals without revealing the internal sample ID."""
        try:
            return fn()
        except SandboxError as exc:
            message = str(exc.args[0]) if exc.args else type(exc).__name__
            if bound_id:
                message = message.replace(bound_id, AGENT_SAMPLE_ID)
            raise ToolError(message) from exc

    @server.tool(
        description="Run the sample once in the network-less sandbox and return its "
        "behavior report. params: phases (install/import/execute), clock_offset_days, "
        "env_set / env_unset (environment changes) and an optional mcp_call (MCP tool "
        "call to make). Omit params for the default run. env_set / env_unset may not "
        "change PATH, HOME, NODE_OPTIONS, NODE_PATH or keys starting with LD_, "
        "FAKETIME, DA_, NPM_CONFIG_, PIP_ or PYTHON, and may not set a canary key."
    )
    def run_sample(
        sample_id: str, params: RunParams = DEFAULT_PARAMS
    ) -> BehaviorReport:
        report = call(lambda: sandbox.run_sample(resolve(sample_id), params))
        return agent_report(report) if bound_id is not None else report

    @server.tool(
        description="Regex-search a run's raw strace output (run_id comes from a "
        f"run_sample report); pattern at most {MAX_PATTERN_CHARS} chars; returns up "
        f"to {MAX_SEARCH_RESULTS} '<run_id>:<line>: <text>' lines."
    )
    def search_trace(run_id: str, pattern: str) -> str:
        return _lines_or(
            call(lambda: sandbox.search_trace(run_id, pattern)), "no matches"
        )

    @server.tool(
        description="List the sample's source files, one path per line, "
        "relative to its source root."
    )
    def list_files(sample_id: str) -> str:
        return _lines_or(
            call(lambda: sandbox.list_files(resolve(sample_id))), "no files"
        )

    @server.tool(
        description="Read lines start..end (1-indexed, inclusive, at most "
        f"{MAX_READ_LINES}) of a source file as '<n>: <text>'; a final "
        "'[truncated: file has N lines]' means the file goes on. A line ending in "
        "'[cut: line has N chars]' shows only its start."
    )
    def read_file(
        sample_id: str, path: str, start: int = 1, end: int = MAX_READ_LINES
    ) -> str:
        return call(lambda: sandbox.read_file(resolve(sample_id), path, start, end))

    @server.tool(
        description="Regex-search the sample's source files; pattern at most "
        f"{MAX_PATTERN_CHARS} chars; returns up to {MAX_SEARCH_RESULTS} "
        "'<relpath>:<line>: <text>' lines. A line ending in '[cut: line has N chars]' "
        "shows only its start; '[skipped: <relpath> ...]' means that file is too big "
        "to search."
    )
    def search_source(sample_id: str, pattern: str) -> str:
        return _lines_or(
            call(lambda: sandbox.search_source(resolve(sample_id), pattern)),
            "no matches",
        )

    return server
