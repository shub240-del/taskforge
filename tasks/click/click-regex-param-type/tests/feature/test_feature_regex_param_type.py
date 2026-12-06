import click
import pytest
import re
from click.testing import CliRunner

def test_regex_export_and_metadata():
    """R1, R2, R4: Verify Regex class exists, inherits from ParamType, has correct name, and is exported."""
    from click import Regex
    from click.types import ParamType

    regex_type = Regex(r"abc")
    assert isinstance(regex_type, ParamType)
    assert Regex.name == "regex"
    assert click.Regex is Regex

def test_regex_init_signature():
    """R3: Verify Regex constructor signature."""
    from click import Regex
    
    # Should not raise
    Regex(pattern=r"^a", flags=re.IGNORECASE, message="Custom error")
    Regex(r"^a")

def test_regex_convert_success():
    """R10: Verify convert returns the string on successful match."""
    from click import Regex
    
    regex_type = Regex(r"^ID-\d{3}$")
    result = regex_type.convert("ID-123", None, None)
    assert result == "ID-123"
    assert isinstance(result, str)

def test_regex_convert_string_logic():
    """R5: Verify convert handles non-string inputs like StringParamType (e.g., bytes)."""
    from click import Regex
    
    regex_type = Regex(r"^abc$")
    # Bytes should be decoded (defaulting to utf-8/argv encoding logic)
    assert regex_type.convert(b"abc", None, None) == "abc"
    # Other types should be cast to str
    assert Regex(r"^123$").convert(123, None, None) == "123"

def test_regex_match_behavior():
    """R6: Verify re.match is used (matches from beginning, but not necessarily full string unless anchored)."""
    from click import Regex
    
    # re.match("abc", "abcdef") is a match
    regex_type = Regex(r"abc")
    assert regex_type.convert("abcdef", None, None) == "abcdef"
    
    # re.match("abc", "xabc") is NOT a match
    with pytest.raises(click.BadParameter):
        regex_type.convert("xabc", None, None)

def test_regex_fail_default_msg():
    """R7, R9: Verify default error message with interpolation."""
    from click import Regex
    
    pattern = r"^\d+$"
    value = "abc"
    regex_type = Regex(pattern)
    
    with pytest.raises(click.BadParameter) as excinfo:
        regex_type.convert(value, None, None)
    
    expected = f'Value "{value}" does not match the pattern "{pattern}"'
    assert expected in str(excinfo.value)

def test_regex_fail_custom_msg():
    """R7, R8: Verify custom error message with interpolation."""
    from click import Regex
    
    pattern = r"^\d+$"
    value = "abc"
    custom_msg = "Input {value} is not like {pattern}"
    regex_type = Regex(pattern, message=custom_msg)
    
    with pytest.raises(click.BadParameter) as excinfo:
        regex_type.convert(value, None, None)
    
    expected = f"Input {value} is not like {pattern}"
    assert expected in str(excinfo.value)

def test_regex_flags_usage():
    """R3, R6: Verify regex flags are respected."""
    from click import Regex
    
    # Without IGNORECASE
    regex_no_flags = Regex(r"^[a-z]+$")
    with pytest.raises(click.BadParameter):
        regex_no_flags.convert("ABC", None, None)
        
    # With IGNORECASE
    regex_with_flags = Regex(r"^[a-z]+$", flags=re.IGNORECASE)
    assert regex_with_flags.convert("ABC", None, None) == "ABC"

def test_regex_cli_integration():
    """R1, R10: Verify Regex works correctly in a Click command."""
    from click import Regex

    @click.command()
    @click.option("--code", type=Regex(r"^[A-Z]{2}-\d{2}$"))
    def cmd(code):
        click.echo(f"Code: {code}")

    runner = CliRunner()
    
    # Valid input
    result = runner.invoke(cmd, ["--code", "XY-12"])
    assert result.exit_code == 0
    assert "Code: XY-12" in result.output

    # Invalid input
    result = runner.invoke(cmd, ["--code", "abc-12"])
    assert result.exit_code != 0
    assert 'Value "abc-12" does not match the pattern "^[A-Z]{2}-\\d{2}$"' in result.output

def test_regex_none_handling():
    """Verify that calling the type with None returns None (standard ParamType behavior)."""
    from click import Regex
    
    regex_type = Regex(r".*")
    # ParamType.__call__ handles None before calling convert
    assert regex_type(None) is None
