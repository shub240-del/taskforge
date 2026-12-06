import click
from click.testing import CliRunner


def test_output_lines_splits():
    @click.command()
    def cli():
        click.echo("a")
        click.echo("b")

    assert CliRunner().invoke(cli).output_lines == ["a", "b"]


def test_output_lines_empty():
    @click.command()
    def cli():
        pass

    assert CliRunner().invoke(cli).output_lines == []
