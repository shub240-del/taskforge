# Implement mutually_exclusive constraint for options

## Background
CLI authors often need to enforce that certain options are not used simultaneously (e.g., `--verbose` and `--quiet`). Currently, this logic must be manually implemented within callbacks. This feature introduces a declarative `mutually_exclusive` parameter to the `Option` class and the `@click.option` decorator to automate this validation.

## Requirements

**R1.** `click.Option.__init__` MUST accept a new parameter `mutually_exclusive: list[str] | None = None`. This value MUST be stored on the instance as `self.mutually_exclusive`.

**R2.** The `click.option` decorator MUST accept a new parameter `mutually_exclusive: list[str] | None = None` and pass it to the `Option` constructor.

**R3.** Validation MUST occur within the `Option.handle_parse_result` method. If `ctx.resilient_parsing` is `True`, validation MUST be skipped.

**R4.** Validation MUST only trigger if the current option is explicitly provided by the user. An option is considered provided if the `source` returned by `self.consume_value(ctx, opts)` is more explicit than `click.core.ParameterSource.DEFAULT` (i.e., `source < ParameterSource.DEFAULT`).

**R5.** If the current option is provided, the implementation MUST iterate through the parameter names in `self.mutually_exclusive`. A conflict is detected if a parameter name in the list (the "other" parameter) is also provided by the user.

**R6.** A parameter named `other_name` is considered provided if:
1. It exists as a key in the `opts` dictionary passed to `handle_parse_result`.
2. OR its source in the context is more explicit than default: `ctx.get_parameter_source(other_name) < click.core.ParameterSource.DEFAULT`.

**R7.** If a conflict is detected, the implementation MUST raise a `click.exceptions.BadOptionUsage` exception. The `ctx` and `option=self` arguments MUST be passed to the exception constructor.

**R8.** The error message for the exception MUST be exactly: `Option "{name}" is mutually exclusive with "{other}".` 
- `{name}` MUST be the result of `self.get_error_hint(ctx)`.
- `{other}` MUST be the result of `other_param.get_error_hint(ctx)`, where `other_param` is the parameter object in `ctx.command.params` whose `.name` matches the conflicting name.

**R9.** If a name in `mutually_exclusive` does not correspond to any parameter defined on the command, that specific name MUST be ignored during validation.

**R10.** An option MUST NOT be considered in conflict with itself, even if its own name is included in its `mutually_exclusive` list.

## Examples

### Example 1: Basic CLI Conflict
```python
@click.command()
@click.option("--apple", mutually_exclusive=["orange"])
@click.option("--orange", mutually_exclusive=["apple"])
def cli(apple, orange):
    pass

# $ python script.py --apple --orange
# Usage: script.py [OPTIONS]
# Try 'script.py --help' for help.
#
# Error: Option "--apple" is mutually exclusive with "--orange".
```

### Example 2: Environment Variable Conflict
```python
@click.command()
@click.option("--apple", envvar="APPLE_OPT", mutually_exclusive=["orange"])
@click.option("--orange", mutually_exclusive=["apple"])
def cli(apple, orange):
    pass

# $ APPLE_OPT=1 python script.py --orange
# Error: Option "--orange" is mutually exclusive with "--apple".
```

## Constraints
- No new dependencies.
- Existing behavior and all existing tests must keep working.
- Keep the public API backward compatible.
- The `mutually_exclusive` list contains parameter names (Python variable names), not flag strings.

## Where to look
- `src/click/core.py`: Modify `Option.__init__` and `Option.handle_parse_result`.
- `src/click/decorators.py`: Update the `option` decorator to accept and pass the new parameter.
