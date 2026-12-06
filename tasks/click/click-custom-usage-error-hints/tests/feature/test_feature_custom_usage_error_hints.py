import click
from click.testing import CliRunner


def test_usage_error_init_and_attribute():
    """R1, R2: UsageError accepts optional hint parameter and exposes hint attribute."""
    from click.exceptions import UsageError

    err1 = UsageError("Invalid config")
    assert err1.hint is None

    err2 = UsageError("Invalid config", hint="Check your .env file.")
    assert err2.hint == "Check your .env file."

    err3 = UsageError("Invalid config", None, "Positional hint")
    assert err3.hint == "Positional hint"


def test_usage_error_show_with_hint():
    """R3: UsageError.show prints hint immediately after main error line prefixed with 'Hint: '."""
    from click.exceptions import UsageError

    runner = CliRunner()

    @click.command()
    def cli():
        raise UsageError("Invalid configuration", hint="Check your .env file for missing keys.")

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Error: Invalid configuration\nHint: Check your .env file for missing keys." in result.output


def test_usage_error_show_without_hint():
    """R3: UsageError.show does not print hint prefix when hint is None."""
    from click.exceptions import UsageError

    runner = CliRunner()

    @click.command()
    def cli():
        raise UsageError("Invalid configuration")

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Error: Invalid configuration" in result.output
    assert "Hint:" not in result.output


def test_bad_parameter_hint():
    """R4, R2: BadParameter accepts hint as fifth argument and stores it in hint attribute."""
    from click.exceptions import BadParameter

    err1 = BadParameter("Must be even", hint="Try using 2, 4, or 6.")
    assert err1.hint == "Try using 2, 4, or 6."

    err2 = BadParameter("Must be even", None, None, None, "Positional hint")
    assert err2.hint == "Positional hint"

    runner = CliRunner()

    @click.command()
    @click.option("--count", type=int)
    def cli(count):
        raise BadParameter("Must be even", hint="Try using 2, 4, or 6.")

    result = runner.invoke(cli, ["--count", "3"])
    assert result.exit_code == 2
    assert "Error: Invalid value: Must be even\nHint: Try using 2, 4, or 6." in result.output


def test_missing_parameter_hint():
    """R5, R2: MissingParameter accepts hint as sixth argument and stores it in hint attribute."""
    from click.exceptions import MissingParameter

    err1 = MissingParameter(message="Missing target", hint="This option is required when --mode is 'sync'.")
    assert err1.hint == "This option is required when --mode is 'sync'."

    err2 = MissingParameter("Missing target", None, None, None, None, "Positional hint")
    assert err2.hint == "Positional hint"

    runner = CliRunner()

    @click.command()
    def cli():
        raise MissingParameter(message="Missing option '--target'.", hint="This option is required when --mode is 'sync'.")

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Hint: This option is required when --mode is 'sync'." in result.output


def test_no_such_option_hint():
    """R6, R2: NoSuchOption accepts hint as fifth argument and stores it in hint attribute."""
    from click.exceptions import NoSuchOption

    err1 = NoSuchOption("--foo", hint="Did you mean --bar?")
    assert err1.hint == "Did you mean --bar?"

    err2 = NoSuchOption("--foo", "No such option '--foo'.", None, None, "Positional hint")
    assert err2.hint == "Positional hint"

    runner = CliRunner()

    @click.command()
    def cli():
        raise NoSuchOption("--foo", hint="Did you mean --bar?")

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Hint: Did you mean --bar?" in result.output


def test_no_such_command_hint():
    """R7, R2: NoSuchCommand accepts hint as fifth argument and stores it in hint attribute."""
    from click.exceptions import NoSuchCommand

    err1 = NoSuchCommand("foo", hint="Try running 'bar' instead.")
    assert err1.hint == "Try running 'bar' instead."

    err2 = NoSuchCommand("foo", "No such command 'foo'.", None, None, "Positional hint")
    assert err2.hint == "Positional hint"

    runner = CliRunner()

    @click.command()
    def cli():
        raise NoSuchCommand("foo", hint="Try running 'bar' instead.")

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Hint: Try running 'bar' instead." in result.output


def test_bad_option_usage_hint():
    """R8, R2: BadOptionUsage accepts hint as fourth argument and stores it in hint attribute."""
    from click.exceptions import BadOptionUsage

    err1 = BadOptionUsage("--foo", "Incorrect option usage", hint="Use --foo=bar format.")
    assert err1.hint == "Use --foo=bar format."

    err2 = BadOptionUsage("--foo", "Incorrect option usage", None, "Positional hint")
    assert err2.hint == "Positional hint"

    runner = CliRunner()

    @click.command()
    def cli():
        raise BadOptionUsage("--foo", "Option '--foo' requires a value.", hint="Use --foo=bar format.")

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Hint: Use --foo=bar format." in result.output


def test_no_args_is_help_error_hint():
    """R9: NoArgsIsHelpError.show prints hint if present."""
    from click.exceptions import NoArgsIsHelpError

    runner = CliRunner()

    @click.command()
    def cli():
        ctx = click.get_current_context()
        err = NoArgsIsHelpError(ctx)
        err.hint = "Pass --help to see available arguments."
        raise err

    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert "Hint: Pass --help to see available arguments." in result.output
