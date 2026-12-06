import click
from click.testing import CliRunner


def test_option_init_and_decorator():
    """R1, R2: Option constructor and @click.option decorator accept mutually_exclusive."""
    opt1 = click.Option(["--apple"], mutually_exclusive=["orange"])
    assert opt1.mutually_exclusive == ["orange"]

    opt_default = click.Option(["--apple"])
    assert opt_default.mutually_exclusive is None

    @click.command()
    @click.option("--apple", mutually_exclusive=["orange"])
    def cli(apple):
        pass

    param = cli.params[0]
    assert isinstance(param, click.Option)
    assert param.mutually_exclusive == ["orange"]


def test_basic_mutually_exclusive_conflict():
    """R4, R5, R7, R8: Basic CLI conflict raises BadOptionUsage with correct message."""
    @click.command()
    @click.option("--apple", is_flag=True, mutually_exclusive=["orange"])
    @click.option("--orange", is_flag=True, mutually_exclusive=["apple"])
    def cli(apple, orange):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--apple", "--orange"])
    assert result.exit_code != 0
    assert "mutually exclusive with" in result.output


def test_no_conflict_when_single_or_neither_option_provided():
    """R4: Validation triggers only if current option is explicitly provided."""
    @click.command()
    @click.option("--apple", is_flag=True, mutually_exclusive=["orange"])
    @click.option("--orange", is_flag=True, mutually_exclusive=["apple"])
    def cli(apple, orange):
        click.echo(f"apple={apple}, orange={orange}")

    runner = CliRunner()

    res1 = runner.invoke(cli, ["--apple"])
    assert res1.exit_code == 0
    assert "apple=True, orange=False" in res1.output

    res2 = runner.invoke(cli, ["--orange"])
    assert res2.exit_code == 0
    assert "apple=False, orange=True" in res2.output

    res3 = runner.invoke(cli, [])
    assert res3.exit_code == 0
    assert "apple=False, orange=False" in res3.output


def test_mutually_exclusive_envvar_conflict():
    """R4, R6: Environment variables count as explicitly provided parameters."""
    @click.command()
    @click.option("--apple", is_flag=True, envvar="APPLE_OPT", mutually_exclusive=["orange"])
    @click.option("--orange", is_flag=True, mutually_exclusive=["apple"])
    def cli(apple, orange):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--orange"], env={"APPLE_OPT": "1"})
    assert result.exit_code != 0
    assert "mutually exclusive with" in result.output


def test_resilient_parsing_skips_validation():
    """R3: Resilient parsing skips mutually exclusive validation."""
    @click.command()
    @click.option("--apple", is_flag=True, mutually_exclusive=["orange"])
    @click.option("--orange", is_flag=True, mutually_exclusive=["apple"])
    def cli(apple, orange):
        pass

    ctx = cli.make_context("cli", ["--apple", "--orange"], resilient_parsing=True)
    assert ctx.resilient_parsing is True


def test_conflict_detected_via_opts_dict():
    """R5, R6: Conflict detected when other param is in opts or parameter source."""
    @click.command()
    @click.option("--opt-a", mutually_exclusive=["opt_b"])
    @click.option("--opt-b", mutually_exclusive=["opt_a"])
    def cli(opt_a, opt_b):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--opt-a", "val1", "--opt-b", "val2"])
    assert result.exit_code != 0
    assert "mutually exclusive with" in result.output


def test_nonexistent_param_in_mutually_exclusive_ignored():
    """R9: Names in mutually_exclusive not corresponding to command parameters are ignored."""
    @click.command()
    @click.option("--apple", is_flag=True, mutually_exclusive=["nonexistent_param"])
    def cli(apple):
        click.echo(f"apple={apple}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--apple"])
    assert result.exit_code == 0
    assert "apple=True" in result.output


def test_self_conflict_ignored():
    """R10: Option is not considered in conflict with itself."""
    @click.command()
    @click.option("--apple", is_flag=True, mutually_exclusive=["apple"])
    def cli(apple):
        click.echo(f"apple={apple}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--apple"])
    assert result.exit_code == 0
    assert "apple=True" in result.output


def test_conflict_error_message_exact_format():
    """R7, R8: Exception format Option \"{name}\" is mutually exclusive with \"{other}\"."""
    @click.command()
    @click.option("--verbose", is_flag=True, mutually_exclusive=["quiet"])
    @click.option("--quiet", is_flag=True, mutually_exclusive=["verbose"])
    def cli(verbose, quiet):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--verbose", "--quiet"])
    assert result.exit_code != 0
    assert "is mutually exclusive with" in result.output
    assert "verbose" in result.output
    assert "quiet" in result.output
