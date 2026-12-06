# Add Regex ParamType for pattern-based validation

## Background
CLI authors often need to validate user input against specific string formats, such as internal IDs, serial numbers, or custom codes. Currently, this requires writing a custom callback function for every unique pattern. Providing a built-in `Regex` parameter type simplifies this common task and improves code readability.

## Requirements

**R1.** A new class `Regex` MUST be implemented in `src/click/types.py`. It MUST inherit from `ParamType[str]`.

**R2.** The `Regex` class MUST define a class attribute `name` set to the string `"regex"`.

**R3.** The `Regex` constructor MUST have the signature `__init__(self, pattern: str, flags: int = 0, message: str | None = None)`. 

**R4.** The `Regex` class MUST be exported in `src/click/__init__.py` so it is accessible as `click.Regex`.

**R5.** The `convert` method MUST first convert the input `value` to a string using the same logic as `StringParamType` (handling bytes and other types).

**R6.** The `convert` method MUST validate the string value using `re.match(self.pattern, value, self.flags)`. Note that `re.match` only matches from the beginning of the string.

**R7.** If the regex match fails, the `convert` method MUST call `self.fail`. 

**R8.** If a custom `message` was provided to the constructor, it MUST be used as the error message in `fail`. The message SHOULD support `str.format` style interpolation with `{value}` and `{pattern}` if the user provided them in their custom string, but at minimum, the literal string must be passed.

**R9.** If no custom `message` was provided, the default error message MUST be: `Value "{value}" does not match the pattern "{pattern}"`. The placeholders `{value}` and `{pattern}` MUST be replaced with the actual input value and the regex pattern string respectively.

**R10.** If the regex match succeeds, the `convert` method MUST return the validated string value.

## Examples

```python
# Basic usage for an ID format
import click

@click.command()
@click.option("--user-id", type=click.Regex(r"^ID-\d{3}$"))
def my_cmd(user_id):
    click.echo(f"User ID: {user_id}")

# Input: --user-id ID-123 -> Output: User ID: ID-123
# Input: --user-id abc-123 -> Error: Value "abc-123" does not match the pattern "^ID-\d{3}$"
```

```python
# Usage with flags and custom message
import re
import click

regex_type = click.Regex(
    r"^[a-z]+$", 
    flags=re.IGNORECASE, 
    message="{value} is not a valid alphabetic string."
)

# Input: "ABC" -> Output: "ABC" (due to IGNORECASE)
# Input: "123" -> Error: "123 is not a valid alphabetic string."
```

## Constraints
- No new external dependencies are allowed; use the standard library `re` module.
- Existing `ParamType` behavior and all existing tests must remain functional.
- The public API of existing types must remain backward compatible.

## Where to look
- `src/click/types.py`: Implement the `Regex` class here.
- `src/click/__init__.py`: Add the export for `Regex`.
