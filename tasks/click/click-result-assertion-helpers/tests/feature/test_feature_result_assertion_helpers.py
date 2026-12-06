import click
from click.testing import CliRunner

def test_assert_exit_code_success():
    """R1, R2, R8: assert_exit_code succeeds when exit codes match."""
    runner = CliRunner()
    @click.command()
    def cmd():
        pass
    result = runner.invoke(cmd)
    result.assert_exit_code(0)

def test_assert_exit_code_failure():
    """R2, R3: assert_exit_code raises AssertionError with specific message on mismatch."""
    import pytest
    runner = CliRunner()
    @click.command()
    def cmd():
        click.echo("Error occurred", err=True, nl=False)
        raise SystemExit(1)
    result = runner.invoke(cmd)
    # The message format must be: Exit code {actual} != {expected}. Stderr:\n{stderr}
    expected_msg = "Exit code 1 != 0. Stderr:\nError occurred"
    with pytest.raises(AssertionError) as excinfo:
        result.assert_exit_code(0)
    assert str(excinfo.value) == expected_msg

def test_assert_exit_code_non_zero():
    """R2: assert_exit_code works for non-zero expected codes."""
    runner = CliRunner()
    @click.command()
    def cmd():
        raise SystemExit(42)
    result = runner.invoke(cmd)
    result.assert_exit_code(42)

def test_assert_exit_code_no_stderr():
    """R3: assert_exit_code message format when stderr is empty."""
    import pytest
    runner = CliRunner()
    @click.command()
    def cmd():
        raise SystemExit(1)
    result = runner.invoke(cmd)
    # Stderr is empty, so message ends with the newline after 'Stderr:'
    expected_msg = "Exit code 1 != 0. Stderr:\n"
    with pytest.raises(AssertionError) as excinfo:
        result.assert_exit_code(0)
    assert str(excinfo.value) == expected_msg

def test_assert_output_contains_success():
    """R4, R5, R8: assert_output_contains succeeds with default count=1."""
    runner = CliRunner()
    @click.command()
    def cmd():
        click.echo("hello world", nl=False)
    result = runner.invoke(cmd)
    result.assert_output_contains("hello")

def test_assert_output_contains_count_success():
    """R4, R5: assert_output_contains succeeds with explicit count."""
    runner = CliRunner()
    @click.command()
    def cmd():
        click.echo("apple apple apple", nl=False)
    result = runner.invoke(cmd)
    result.assert_output_contains("apple", count=3)

def test_assert_output_contains_failure():
    """R5, R6: assert_output_contains raises AssertionError with specific message on mismatch."""
    import pytest
    runner = CliRunner()
    @click.command()
    def cmd():
        click.echo("apple apple", nl=False)
    result = runner.invoke(cmd)
    # The message format must be: '{text}' found {actual} times (expected {expected}). Output:\n{output}
    expected_msg = "'apple' found 2 times (expected 3). Output:\napple apple"
    with pytest.raises(AssertionError) as excinfo:
        result.assert_output_contains("apple", count=3)
    assert str(excinfo.value) == expected_msg

def test_assert_output_contains_zero_actual():
    """R5, R6: assert_output_contains handles zero actual occurrences."""
    import pytest
    runner = CliRunner()
    @click.command()
    def cmd():
        click.echo("banana", nl=False)
    result = runner.invoke(cmd)
    expected_msg = "'apple' found 0 times (expected 1). Output:\nbanana"
    with pytest.raises(AssertionError) as excinfo:
        result.assert_output_contains("apple")
    assert str(excinfo.value) == expected_msg

def test_assert_output_contains_invalid_count():
    """R7: assert_output_contains raises ValueError if count < 1."""
    import pytest
    runner = CliRunner()
    @click.command()
    def cmd():
        pass
    result = runner.invoke(cmd)
    for c in [0, -1]:
        with pytest.raises(ValueError) as excinfo:
            result.assert_output_contains("foo", count=c)
        assert str(excinfo.value) == "count must be >= 1"

def test_result_methods_public():
    """R8: assert_exit_code and assert_output_contains are public methods of Result."""
    from click.testing import Result
    assert hasattr(Result, "assert_exit_code")
    assert callable(Result.assert_exit_code)
    assert not Result.assert_exit_code.__name__.startswith("_")
    assert hasattr(Result, "assert_output_contains")
    assert callable(Result.assert_output_contains)
    assert not Result.assert_output_contains.__name__.startswith("_")
