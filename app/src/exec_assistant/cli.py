import asyncio
import json

import click
import structlog
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from exec_assistant.config import get_settings
from exec_assistant.models import PipelineOutput

logger = structlog.get_logger(__name__)
console = Console()


def _render_output(output: PipelineOutput) -> None:
    # Summary panel
    console.print(Panel(output.sequence.summary, title="[bold cyan]Executive Summary[/]", border_style="cyan"))

    # Time blocks table
    table = Table(title="Your Sequence", show_header=True, header_style="bold magenta")
    table.add_column("Offset", style="dim", width=8)
    table.add_column("Duration", width=10)
    table.add_column("Task", min_width=30)
    table.add_column("Rationale", style="dim")
    for block in output.sequence.time_blocks:
        table.add_row(
            f"+{block.start_offset_minutes}m",
            f"{block.duration_minutes} min",
            block.task,
            block.rationale,
        )
    console.print(table)

    # Gaps
    if output.gaps.gaps:
        console.print("\n[bold yellow]Don't Forget[/]")
        for gap in output.gaps.gaps:
            console.print(f"  [yellow]·[/] [bold]{gap.title}[/] [{gap.gap_type}]")
            console.print(f"    → {gap.suggested_action}")

    # Write-back actions
    if output.sequence.write_back_actions:
        console.print("\n[bold green]Actions Taken[/]")
        for action in output.sequence.write_back_actions:
            console.print(
                f"  [green]✓[/] {action.action_type.replace('_', ' ')} "
                f"(triggered by: '{action.triggered_by}')"
            )

    # Footer
    console.print(
        Text(
            f"\nrun:{output.run_id}  |  {output.run_duration_seconds}s  |  {output.model}",
            style="dim",
        )
    )


@click.group()
def cli() -> None:
    """Exec Assistant — personal sequencing and executive intelligence."""


@cli.command()
@click.argument("prompt")
@click.option("--window", "-w", default=None, help="Time window, e.g. 'next 2 hours', 'today'")
@click.option("--folder", "-f", default=None, help="Filter Obsidian notes to this folder")
@click.option("--tag", "-t", default=None, help="Filter Obsidian notes to this tag")
@click.option("--json-output", is_flag=True, default=False, help="Output raw JSON")
def ask(
    prompt: str,
    window: str | None,
    folder: str | None,
    tag: str | None,
    json_output: bool,
) -> None:
    """Ask the assistant what to do. PROMPT is your query."""
    from exec_assistant.pipeline import run_pipeline

    settings = get_settings()
    time_window = window or settings.default_time_window

    console.print(f"[dim]Running pipeline for: {time_window!r}…[/]")

    output: PipelineOutput = asyncio.run(
        run_pipeline(
            prompt=prompt,
            time_window=time_window,
            settings=settings,
            obsidian_folder=folder,
            obsidian_tag=tag,
        )
    )

    if json_output:
        click.echo(output.model_dump_json(indent=2))
    else:
        _render_output(output)


@cli.command()
def bot() -> None:
    """Start the Telegram bot (blocking)."""
    from exec_assistant.delivery.telegram import start_bot

    settings = get_settings()
    console.print("[cyan]Starting Telegram bot…[/] Press Ctrl+C to stop.")
    start_bot(settings)


@cli.command("email-listen")
def email_listen() -> None:
    """Start the email reply listener (blocking, polls every 30 seconds)."""
    from exec_assistant.delivery.email import start_email_listener

    settings = get_settings()
    console.print("[cyan]Starting email listener…[/] Press Ctrl+C to stop.")
    start_email_listener(settings)
