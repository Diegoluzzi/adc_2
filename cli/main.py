import json
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import print as rprint

from agent.config import Settings, configure_logging, get_settings
from agent.core import ProspectingAgent
from agent.models import IdealResellerProfile

app = typer.Typer(
    name="onmotus",
    help="Agente de prospecção de novos revendedores da OnMotus",
    add_completion=False,
)
console = Console()


@app.command()
def prospect(
    segments: Annotated[str, typer.Option("--segments", "-s", help="Segmentos-alvo separados por vírgula, ex: 'varejo,distribuidora'")],
    states: Annotated[str, typer.Option("--states", help="Estados-alvo separados por vírgula, ex: 'SP,MG,RJ'")],
    keywords: Annotated[str, typer.Option("--keywords", "-k", help="Palavras-chave para busca, ex: 'material construção revendedor'")],
    value_proposition: Annotated[str, typer.Option("--value-prop", help="Proposta de valor da OnMotus")] = (
        "Parceria com a OnMotus oferece margens competitivas, suporte comercial dedicado, "
        "treinamento técnico e acesso a um portfólio exclusivo de produtos."
    ),
    min_size: Annotated[str, typer.Option("--min-size", help="Porte mínimo: MEI, ME, EPP, MEDIO, GRANDE")] = "ME",
    leads_csv: Annotated[str | None, typer.Option("--leads-csv", help="Caminho para CSV de leads existentes")] = None,
    output_dir: Annotated[str, typer.Option("--output-dir", help="Diretório para salvar sessões")] = "sessions",
) -> None:
    """Inicia uma sessão de prospecção de novos revendedores."""
    try:
        settings = get_settings()
    except Exception as exc:
        console.print(f"[red]Erro ao carregar configurações: {exc}[/red]")
        console.print("[yellow]Certifique-se de ter um arquivo .env com ANTHROPIC_API_KEY[/yellow]")
        raise typer.Exit(1)

    settings.output_dir = output_dir
    configure_logging(settings.log_level)

    profile = IdealResellerProfile(
        target_segments=[s.strip() for s in segments.split(",")],
        target_states=[s.strip().upper() for s in states.split(",")],
        min_company_size=min_size.upper(),
        keywords=[k.strip() for k in keywords.split(",")],
        value_proposition=value_proposition,
    )

    console.print(Panel.fit(
        f"[bold cyan]OnMotus Prospecting Agent[/bold cyan]\n"
        f"Segmentos: {', '.join(profile.target_segments)}\n"
        f"Estados: {', '.join(profile.target_states)}\n"
        f"Palavras-chave: {', '.join(profile.keywords)}\n"
        f"Porte mínimo: {profile.min_company_size}",
        title="Iniciando Prospecção",
    ))

    agent = ProspectingAgent(settings=settings)

    with console.status("[bold green]Agente em execução...[/bold green]", spinner="dots"):
        session = agent.run(profile=profile, leads_csv=leads_csv)
        # Parse results from message history (run modifies internal state)
        # The _parse_session_from_messages is called at end of run if needed

    _print_session_results(session)

    session_file = Path(output_dir) / f"{session.session_id}.json"
    console.print(f"\n[dim]Sessão salva em: {session_file}[/dim]")


@app.command()
def show(
    session_file: Annotated[str, typer.Argument(help="Caminho para o arquivo de sessão JSON")],
) -> None:
    """Exibe os resultados de uma sessão de prospecção salva."""
    path = Path(session_file)
    if not path.exists():
        console.print(f"[red]Arquivo não encontrado: {session_file}[/red]")
        raise typer.Exit(1)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        console.print(f"[red]Erro ao ler sessão: {exc}[/red]")
        raise typer.Exit(1)

    console.print(Panel.fit(
        f"[bold]Sessão:[/bold] {data.get('session_id')}\n"
        f"[bold]Criada em:[/bold] {data.get('created_at', '')[:19]}\n"
        f"[bold]Total de leads:[/bold] {len(data.get('results', []))}",
        title="Sessão de Prospecção",
    ))

    results = data.get("results", [])
    if not results:
        console.print("[yellow]Nenhum lead qualificado nesta sessão.[/yellow]")
        return

    table = Table(title="Leads Qualificados", show_lines=True)
    table.add_column("Tier", style="bold", width=5)
    table.add_column("Score", width=7)
    table.add_column("Empresa", style="cyan")
    table.add_column("Segmento")
    table.add_column("Estado", width=6)
    table.add_column("Porte", width=8)
    table.add_column("Pontos Fortes")

    tier_color = {"A": "green", "B": "yellow", "C": "blue", "desqualificado": "red"}

    for r in sorted(results, key=lambda x: -x.get("score", 0)):
        tier = r.get("tier", "?")
        color = tier_color.get(tier, "white")
        lead = r.get("lead", {})
        strengths = "; ".join(r.get("strengths", [])[:2])
        table.add_row(
            f"[{color}]{tier}[/{color}]",
            f"{r.get('score', 0):.2f}",
            lead.get("name", "-"),
            lead.get("segment", "-") or "-",
            lead.get("state", "-") or "-",
            lead.get("company_size", "-") or "-",
            strengths or "-",
        )

    console.print(table)

    # Show outreach messages for Tier A
    tier_a = [r for r in results if r.get("tier") == "A" and r.get("outreach_message")]
    if tier_a:
        console.print("\n[bold green]Mensagens de Abordagem — Tier A[/bold green]")
        for r in tier_a:
            lead = r.get("lead", {})
            console.print(Panel(
                r["outreach_message"],
                title=f"[cyan]{lead.get('name', 'Lead')}[/cyan]",
                border_style="green",
            ))

    summary = data.get("summary", "")
    if summary:
        console.print(Panel(summary, title="Resumo do Agente", border_style="dim"))


def _print_session_results(session: object) -> None:
    from agent.models import ProspectingSession
    if not isinstance(session, ProspectingSession):
        return

    results = session.results
    if not results:
        console.print("[yellow]Nenhum lead foi qualificado nesta sessão.[/yellow]")
        console.print("[dim]Isso pode acontecer quando o agente ainda não parseou os resultados internamente.[/dim]")
        console.print("[dim]Use 'onmotus show <session_file>' para ver o JSON completo.[/dim]")

        if session.summary:
            console.print(Panel(session.summary, title="Resumo do Agente", border_style="dim"))
        return

    tiers = {"A": [], "B": [], "C": [], "desqualificado": []}
    for r in results:
        tiers.setdefault(r.tier, []).append(r)

    console.print(f"\n[bold]Resultado:[/bold] {len(results)} leads qualificados")
    for tier, items in tiers.items():
        if items:
            color = {"A": "green", "B": "yellow", "C": "blue", "desqualificado": "red"}.get(tier, "white")
            console.print(f"  [{color}]Tier {tier}:[/{color}] {len(items)} leads")

    tier_a = tiers.get("A", [])
    if tier_a:
        console.print("\n[bold green]Leads Tier A:[/bold green]")
        for r in tier_a:
            console.print(f"  • [cyan]{r.lead.name}[/cyan] — score {r.score:.2f}")
            if r.strengths:
                console.print(f"    Pontos fortes: {'; '.join(r.strengths[:2])}")
            if r.outreach_message:
                console.print(Panel(
                    r.outreach_message,
                    title=f"Abordagem — {r.lead.name}",
                    border_style="green",
                ))

    if session.summary:
        console.print(Panel(session.summary, title="Resumo do Agente", border_style="dim"))


if __name__ == "__main__":
    app()
